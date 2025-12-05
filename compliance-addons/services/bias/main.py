#!/usr/bin/env python3
"""
Bias Detection Service
Provides fairness monitoring and bias detection for AI models.
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import asyncio
from enum import Enum

from fastapi import FastAPI, Header, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from celery import Celery

# Bias detection libraries
from aif360.metrics import BinaryLabelDatasetMetric, ClassificationMetric
from aif360.datasets import BinaryLabelDataset
from aif360.algorithms.preprocessing import Reweighing
from fairlearn.metrics import demographic_parity_difference, equal_opportunity_difference
import pandas as pd
import numpy as np

from shared.auth import require_api_key, Tenant
from shared.audit import append_audit_entry
from shared.models import get_db, BiasScan, Model
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bias")

app = FastAPI(
    title="Bias Detection Service",
    description="Bias Detection and Fairness Monitoring Service",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class BiasScanRequest(BaseModel):
    """Request for bias scan."""
    model_id: str
    protected_attribute: str
    dataset_name: str
    dataset_path: Optional[str] = None
    dataset_data: Optional[List[Dict[str, Any]]] = None
    threshold: float = 0.8
    scan_type: str = "batch"  # batch, real_time, scheduled
    privileged_value: Optional[Any] = 1
    unprivileged_value: Optional[Any] = 0

class BiasScanResponse(BaseModel):
    """Response for bias scan."""
    scan_id: str
    status: str
    results: Optional[Dict[str, Any]] = None
    alerts: Optional[List[Dict[str, Any]]] = None
    timestamp: str

class ContinuousBiasMonitor:
    """Continuous bias monitoring for production models."""
    
    def __init__(self):
        self.monitoring_active = False
        self.scan_interval = 3600  # 1 hour
        self.alert_thresholds = {
            "disparate_impact": 0.8,
            "demographic_parity": 0.1,
            "equal_opportunity": 0.1
        }
    
    async def start_monitoring(self):
        """Start continuous bias monitoring."""
        self.monitoring_active = True
        while self.monitoring_active:
            try:
                await self._run_scheduled_scans()
                await asyncio.sleep(self.scan_interval)
            except Exception as e:
                logger.error(f"Error in bias monitoring: {str(e)}")
                await asyncio.sleep(60)  # Wait 1 min before retry
    
    def stop_monitoring(self):
        """Stop continuous bias monitoring."""
        self.monitoring_active = False
    
    async def _run_scheduled_scans(self):
        """Run scheduled bias scans for all active models."""
        # Get all models that have monitoring enabled
        # In production: query database for models with monitoring enabled
        pass

# Initialize bias monitor
bias_monitor = ContinuousBiasMonitor()

# Database setup (for demo - use proper connection string in production)
DATABASE_URL = "sqlite:///./bias_service.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class BiasAnalyzer:
    """Main bias analysis engine."""
    
    def __init__(self):
        self.metrics_cache = {}
    
    async def run_bias_scan(self, request: BiasScanRequest) -> Dict[str, Any]:
        """Run comprehensive bias scan."""
        try:
            logger.info(f"Starting bias scan for model {request.model_id}, attribute {request.protected_attribute}")
            
            # Load dataset
            dataset = await self._load_dataset(request)
            if dataset is None:
                raise ValueError("Failed to load dataset")
            
            # Prepare dataset for AIF360
            aif_dataset = self._prepare_aif360_dataset(dataset, request.protected_attribute)
            
            # Run bias analysis
            results = {}
            
            # 1. Demographic Parity Analysis
            results["demographic_parity"] = self._calculate_demographic_parity(aif_dataset)
            
            # 2. Equal Opportunity Analysis
            results["equal_opportunity"] = self._calculate_equal_opportunity(aif_dataset)
            
            # 3. Equalized Odds Analysis
            results["equalized_odds"] = self._calculate_equalized_odds(aif_dataset)
            
            # 4. Disparate Impact
            results["disparate_impact"] = self._calculate_disparate_impact(aif_dataset)
            
            # 5. Statistical Parity Difference
            results["statistical_parity"] = self._calculate_statistical_parity(aif_dataset)
            
            # Generate alerts based on thresholds
            alerts = self._generate_bias_alerts(results, request.threshold)
            
            # Calculate overall bias score
            overall_bias_score = self._calculate_overall_bias_score(results)
            
            # Prepare comprehensive results
            scan_results = {
                "scan_id": f"bias-{int(time.time())}",
                "timestamp": datetime.utcnow().isoformat(),
                "model_id": request.model_id,
                "protected_attribute": request.protected_attribute,
                "dataset_size": len(dataset),
                "metrics": results,
                "overall_bias_score": overall_bias_score,
                "threshold": request.threshold,
                "alerts": alerts,
                "recommendations": self._generate_recommendations(results, alerts)
            }
            
            # Store results in database
            await self._store_scan_results(scan_results)
            
            logger.info(f"Bias scan completed for model {request.model_id}")
            return scan_results
            
        except Exception as e:
            logger.error(f"Error running bias scan: {str(e)}")
            raise
    
    async def _load_dataset(self, request: BiasScanRequest) -> Optional[pd.DataFrame]:
        """Load dataset from various sources."""
        try:
            if request.dataset_data:
                # Direct data provided
                return pd.DataFrame(request.dataset_data)
            elif request.dataset_path:
                # Load from file path
                return pd.read_csv(request.dataset_path)
            else:
                # Generate synthetic dataset for demo
                return self._generate_synthetic_dataset(request)
        except Exception as e:
            logger.error(f"Error loading dataset: {str(e)}")
            return None
    
    def _generate_synthetic_dataset(self, request: BiasScanRequest) -> pd.DataFrame:
        """Generate synthetic dataset for demo purposes."""
        np.random.seed(42)
        n_samples = 1000
        
        # Generate synthetic features
        data = {
            "age": np.random.randint(18, 80, n_samples),
            "income": np.random.normal(50000, 20000, n_samples),
            "education": np.random.choice(["high_school", "bachelor", "master", "phd"], n_samples),
            "credit_score": np.random.randint(300, 850, n_samples),
            "protected_attribute": np.random.choice([0, 1], n_samples),  # Binary protected attribute
            "target": np.random.choice([0, 1], n_samples)  # Binary target variable
        }
        
        return pd.DataFrame(data)
    
    def _prepare_aif360_dataset(self, df: pd.DataFrame, protected_attribute: str) -> BinaryLabelDataset:
        """Prepare dataset for AIF360 analysis."""
        # Identify label column (assuming 'target' or 'label')
        label_col = "target" if "target" in df.columns else "label"
        
        # Ensure protected attribute is binary
        if df[protected_attribute].nunique() > 2:
            logger.warning(f"Protected attribute {protected_attribute} has more than 2 values, converting to binary")
            # Convert to binary (median split)
            median_val = df[protected_attribute].median()
            df[protected_attribute] = (df[protected_attribute] > median_val).astype(int)
        
        # Prepare AIF360 dataset
        return BinaryLabelDataset(
            df=df,
            label_names=[label_col],
            protected_attribute_names=[protected_attribute]
        )
    
    def _calculate_demographic_parity(self, dataset: BinaryLabelDataset) -> Dict[str, Any]:
        """Calculate demographic parity metrics."""
        try:
            metric = BinaryLabelDatasetMetric(
                dataset,
                privileged_groups=[{dataset.protected_attribute_names[0]: 1}],
                unprivileged_groups=[{dataset.protected_attribute_names[0]: 0}]
            )
            
            return {
                "metric": "demographic_parity",
                "rate_privileged": float(metric.positive_rate(privileged=True)),
                "rate_unprivileged": float(metric.positive_rate(privileged=False)),
                "difference": float(metric.statistical_parity_difference()),
                "ratio": float(metric.disparate_impact())
            }
        except Exception as e:
            logger.error(f"Error calculating demographic parity: {str(e)}")
            return {"metric": "demographic_parity", "error": str(e)}
    
    def _calculate_equal_opportunity(self, dataset: BinaryLabelDataset) -> Dict[str, Any]:
        """Calculate equal opportunity metrics."""
        try:
            metric = BinaryLabelDatasetMetric(
                dataset,
                privileged_groups=[{dataset.protected_attribute_names[0]: 1}],
                unprivileged_groups=[{dataset.protected_attribute_names[0]: 0}]
            )
            
            return {
                "metric": "equal_opportunity",
                "tpr_privileged": float(metric.true_positive_rate(privileged=True)),
                "tpr_unprivileged": float(metric.true_positive_rate(privileged=False)),
                "difference": float(metric.equal_opportunity_difference())
            }
        except Exception as e:
            logger.error(f"Error calculating equal opportunity: {str(e)}")
            return {"metric": "equal_opportunity", "error": str(e)}
    
    def _calculate_equalized_odds(self, dataset: BinaryLabelDataset) -> Dict[str, Any]:
        """Calculate equalized odds metrics."""
        try:
            metric = BinaryLabelDatasetMetric(
                dataset,
                privileged_groups=[{dataset.protected_attribute_names[0]: 1}],
                unprivileged_groups=[{dataset.protected_attribute_names[0]: 0}]
            )
            
            return {
                "metric": "equalized_odds",
                "tpr_difference": float(metric.equal_opportunity_difference()),
                "fpr_difference": float(metric.false_positive_rate_difference())
            }
        except Exception as e:
            logger.error(f"Error calculating equalized odds: {str(e)}")
            return {"metric": "equalized_odds", "error": str(e)}
    
    def _calculate_disparate_impact(self, dataset: BinaryLabelDataset) -> Dict[str, Any]:
        """Calculate disparate impact ratio."""
        try:
            metric = BinaryLabelDatasetMetric(
                dataset,
                privileged_groups=[{dataset.protected_attribute_names[0]: 1}],
                unprivileged_groups=[{dataset.protected_attribute_names[0]: 0}]
            )
            
            return {
                "metric": "disparate_impact",
                "ratio": float(metric.disparate_impact()),
                "is_compliant": float(metric.disparate_impact()) >= 0.8
            }
        except Exception as e:
            logger.error(f"Error calculating disparate impact: {str(e)}")
            return {"metric": "disparate_impact", "error": str(e)}
    
    def _calculate_statistical_parity(self, dataset: BinaryLabelDataset) -> Dict[str, Any]:
        """Calculate statistical parity difference."""
        try:
            metric = BinaryLabelDatasetMetric(
                dataset,
                privileged_groups=[{dataset.protected_attribute_names[0]: 1}],
                unprivileged_groups=[{dataset.protected_attribute_names[0]: 0}]
            )
            
            return {
                "metric": "statistical_parity",
                "difference": float(metric.statistical_parity_difference()),
                "is_compliant": abs(metric.statistical_parity_difference()) <= 0.1
            }
        except Exception as e:
            logger.error(f"Error calculating statistical parity: {str(e)}")
            return {"metric": "statistical_parity", "error": str(e)}
    
    def _generate_bias_alerts(self, results: Dict[str, Any], threshold: float) -> List[Dict[str, Any]]:
        """Generate alerts based on bias metrics."""
        alerts = []
        
        # Check disparate impact
        if "disparate_impact" in results and "ratio" in results["disparate_impact"]:
            if results["disparate_impact"]["ratio"] < threshold:
                alerts.append({
                    "type": "disparate_impact",
                    "severity": "high" if results["disparate_impact"]["ratio"] < 0.5 else "medium",
                    "message": f"Disparate impact ratio ({results['disparate_impact']['ratio']:.3f}) below threshold ({threshold})",
                    "value": results["disparate_impact"]["ratio"],
                    "threshold": threshold
                })
        
        # Check demographic parity
        if "demographic_parity" in results and "difference" in results["demographic_parity"]:
            diff = abs(results["demographic_parity"]["difference"])
            if diff > 0.1:  # 10% threshold
                alerts.append({
                    "type": "demographic_parity",
                    "severity": "high" if diff > 0.2 else "medium",
                    "message": f"Demographic parity difference ({diff:.3f}) exceeds 10% threshold",
                    "value": results["demographic_parity"]["difference"],
                    "threshold": 0.1
                })
        
        return alerts
    
    def _calculate_overall_bias_score(self, results: Dict[str, Any]) -> float:
        """Calculate overall bias score (0-1, lower is better)."""
        score_components = []
        
        # Disparate impact (penalize deviation from 1.0)
        if "disparate_impact" in results and "ratio" in results["disparate_impact"]:
            di_ratio = results["disparate_impact"]["ratio"]
            score_components.append(abs(1.0 - di_ratio))
        
        # Statistical parity difference (penalize large differences)
        if "statistical_parity" in results and "difference" in results["statistical_parity"]:
            sp_diff = abs(results["statistical_parity"]["difference"])
            score_components.append(min(sp_diff, 1.0))
        
        # Equal opportunity difference
        if "equal_opportunity" in results and "difference" in results["equal_opportunity"]:
            eo_diff = abs(results["equal_opportunity"]["difference"])
            score_components.append(min(eo_diff, 1.0))
        
        return min(np.mean(score_components), 1.0) if score_components else 0.0
    
    def _generate_recommendations(self, results: Dict[str, Any], alerts: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations for bias mitigation."""
        recommendations = []
        
        for alert in alerts:
            if alert["type"] == "disparate_impact":
                recommendations.extend([
                    "Consider reweighting training data to reduce disparate impact",
                    "Evaluate if protected attributes should be excluded from model training",
                    "Review data collection and sampling procedures for bias"
                ])
            elif alert["type"] == "demographic_parity":
                recommendations.extend([
                    "Apply post-processing fairness constraints",
                    "Consider using fairness-aware machine learning algorithms",
                    "Implement threshold adjustments for different groups"
                ])
            else:
                recommendations.append("Review model training process and data preparation")
        
        return list(set(recommendations))  # Remove duplicates
    
    async def _store_scan_results(self, results: Dict[str, Any]):
        """Store scan results in database."""
        try:
            # In production: store in database
            logger.info(f"Storing bias scan results: {results['scan_id']}")
        except Exception as e:
            logger.error(f"Error storing scan results: {str(e)}")

# Initialize bias analyzer
bias_analyzer = BiasAnalyzer()

@app.post("/v1/bias/scan")
async def run_bias_scan(
    request: BiasScanRequest,
    background_tasks: BackgroundTasks,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key),
    db: Session = Depends(get_db)
):
    """Run bias detection scan."""
    try:
        # Validate request
        if not request.model_id or not request.protected_attribute:
            raise HTTPException(status_code=400, detail="model_id and protected_attribute are required")
        
        # Check tenant access to model
        # In production: verify tenant has access to this model
        
        # Audit log
        correlation_id = f"bias-scan-{int(time.time() * 1000000)}"
        
        if request.scan_type == "batch":
            # Run synchronously for batch scans
            results = await bias_analyzer.run_bias_scan(request)
            
            append_audit_entry(
                tenant_id=tenant.id,
                action="bias_scan",
                model_id=request.model_id,
                correlator=correlation_id,
                meta={
                    "protected_attribute": request.protected_attribute,
                    "scan_type": request.scan_type,
                    "threshold": request.threshold
                }
            )
            
            return BiasScanResponse(
                scan_id=results["scan_id"],
                status="completed",
                results=results,
                alerts=results.get("alerts", []),
                timestamp=results["timestamp"]
            )
        else:
            # Start background task for real-time or scheduled scans
            background_tasks.add_task(
                bias_analyzer.run_bias_scan,
                request
            )
            
            return BiasScanResponse(
                scan_id=correlation_id,
                status="processing",
                timestamp=datetime.utcnow().isoformat()
            )
            
    except Exception as e:
        logger.error(f"Error running bias scan: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Bias scan failed: {str(e)}")

@app.get("/v1/bias/scan/{scan_id}/results")
async def get_scan_results(
    scan_id: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get bias scan results."""
    # In production: retrieve from database
    # For demo: return placeholder
    return {
        "scan_id": scan_id,
        "status": "completed",
        "results": {
            "overall_bias_score": 0.15,
            "disparate_impact": {"ratio": 0.85, "is_compliant": True},
            "demographic_parity": {"difference": 0.05, "is_compliant": True}
        },
        "alerts": [],
        "recommendations": []
    }

@app.get("/v1/bias/metrics")
async def get_bias_metrics(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get bias detection metrics."""
    return {
        "total_scans": 0,
        "average_bias_score": 0.0,
        "active_alerts": 0,
        "compliance_rate": 1.0,
        "monitoring_active": bias_monitor.monitoring_active
    }

@app.post("/v1/bias/monitoring/start")
async def start_bias_monitoring(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Start continuous bias monitoring."""
    if not bias_monitor.monitoring_active:
        # Start monitoring in background
        asyncio.create_task(bias_monitor.start_monitoring())
    
    return {"status": "monitoring_started", "monitoring_active": True}

@app.post("/v1/bias/monitoring/stop")
async def stop_bias_monitoring(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Stop continuous bias monitoring."""
    bias_monitor.stop_monitoring()
    return {"status": "monitoring_stopped", "monitoring_active": False}

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "bias_detection",
        "version": "1.0.0",
        "timestamp": time.time(),
        "monitoring_active": bias_monitor.monitoring_active
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8002,
        reload=False,
        access_log=True
    )