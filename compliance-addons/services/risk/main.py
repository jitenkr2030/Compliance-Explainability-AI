#!/usr/bin/env python3
"""
Risk & Health Scanner Service
Monitors model performance, data drift, and concept drift.
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import asyncio
from enum import Enum

from fastapi import FastAPI, Header, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.ensemble import IsolationForest
from sklearn.decomposition import PCA
from collections import deque

# Time series analysis
from statsmodels.tsa.stattools import adfuller
from statsmodels.tsa.seasonal import seasonal_decompose

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("risk")

app = FastAPI(
    title="Risk & Health Scanner Service",
    description="Model Risk, Drift Detection, and Performance Monitoring",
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
class RiskScanRequest(BaseModel):
    """Request for risk scan."""
    model_id: str
    scan_type: str  # data_drift, concept_drift, performance, security
    reference_data: Optional[List[Dict[str, Any]]] = None
    current_data: Optional[List[Dict[str, Any]]] = None
    thresholds: Optional[Dict[str, float]] = None
    window_size: int = 1000
    sensitivity: str = "medium"  # low, medium, high

class RiskScanResponse(BaseModel):
    """Response for risk scan."""
    scan_id: str
    status: str
    risk_score: float
    drift_detected: bool
    metrics: Dict[str, Any]
    alerts: List[Dict[str, Any]]
    recommendations: List[str]
    timestamp: str

class DriftType(Enum):
    """Types of data drift."""
    POPULATION_DRIFT = "population_drift"
    FEATURE_DRIFT = "feature_drift"
    LABEL_DRIFT = "label_drift"
    CONCEPT_DRIFT = "concept_drift"

class RiskAnalyzer:
    """Main risk analysis engine."""
    
    def __init__(self):
        self.drift_detectors = {}
        self.performance_history = {}
        self.alert_thresholds = {
            "data_drift": 0.05,      # 5% threshold for significant drift
            "concept_drift": 0.1,    # 10% threshold for concept drift
            "performance_drop": 0.05  # 5% performance drop
        }
    
    async def run_risk_scan(self, request: RiskScanRequest) -> Dict[str, Any]:
        """Run comprehensive risk scan."""
        try:
            logger.info(f"Starting risk scan for model {request.model_id}, type: {request.scan_type}")
            
            # Route to appropriate scan type
            if request.scan_type == "data_drift":
                results = await self._scan_data_drift(request)
            elif request.scan_type == "concept_drift":
                results = await self._scan_concept_drift(request)
            elif request.scan_type == "performance":
                results = await self._scan_performance(request)
            elif request.scan_type == "security":
                results = await self._scan_security(request)
            else:
                raise ValueError(f"Unsupported scan type: {request.scan_type}")
            
            # Generate risk score
            risk_score = self._calculate_risk_score(results)
            
            # Check if drift is detected
            drift_detected = self._detect_drift(results, request.thresholds)
            
            # Generate alerts
            alerts = self._generate_risk_alerts(results, risk_score, request.thresholds)
            
            # Generate recommendations
            recommendations = self._generate_risk_recommendations(results, alerts)
            
            # Prepare comprehensive results
            scan_results = {
                "scan_id": f"risk-{int(time.time())}",
                "timestamp": datetime.utcnow().isoformat(),
                "model_id": request.model_id,
                "scan_type": request.scan_type,
                "risk_score": risk_score,
                "drift_detected": drift_detected,
                "metrics": results,
                "alerts": alerts,
                "recommendations": recommendations,
                "sensitivity": request.sensitivity
            }
            
            # Store results and update history
            await self._store_risk_results(scan_results)
            
            logger.info(f"Risk scan completed for model {request.model_id}")
            return scan_results
            
        except Exception as e:
            logger.error(f"Error running risk scan: {str(e)}")
            raise
    
    async def _scan_data_drift(self, request: RiskScanRequest) -> Dict[str, Any]:
        """Scan for data drift."""
        try:
            # Load data
            ref_data = await self._load_reference_data(request)
            curr_data = await self._load_current_data(request)
            
            if ref_data is None or curr_data is None:
                # Generate synthetic data for demo
                ref_data, curr_data = self._generate_synthetic_drift_data()
            
            # Statistical drift detection
            drift_metrics = self._detect_statistical_drift(ref_data, curr_data)
            
            # Distribution drift detection
            distribution_metrics = self._detect_distribution_drift(ref_data, curr_data)
            
            # Feature drift detection
            feature_metrics = self._detect_feature_drift(ref_data, curr_data)
            
            return {
                "scan_type": "data_drift",
                "reference_samples": len(ref_data),
                "current_samples": len(curr_data),
                "statistical_drift": drift_metrics,
                "distribution_drift": distribution_metrics,
                "feature_drift": feature_metrics,
                "overall_drift_score": np.mean([
                    drift_metrics.get("overall_score", 0),
                    distribution_metrics.get("overall_score", 0),
                    feature_metrics.get("overall_score", 0)
                ])
            }
            
        except Exception as e:
            logger.error(f"Error in data drift detection: {str(e)}")
            return {"scan_type": "data_drift", "error": str(e)}
    
    async def _scan_concept_drift(self, request: RiskScanRequest) -> Dict[str, Any]:
        """Scan for concept drift."""
        try:
            # Load time-series data
            time_series_data = await self._load_time_series_data(request)
            
            if time_series_data is None:
                # Generate synthetic time series for demo
                time_series_data = self._generate_synthetic_timeseries()
            
            # Sliding window analysis
            window_analysis = self._analyze_sliding_windows(time_series_data, request.window_size)
            
            # Change point detection
            change_points = self._detect_change_points(time_series_data)
            
            # Trend analysis
            trend_analysis = self._analyze_trends(time_series_data)
            
            return {
                "scan_type": "concept_drift",
                "time_series_length": len(time_series_data),
                "sliding_window_analysis": window_analysis,
                "change_points": change_points,
                "trend_analysis": trend_analysis,
                "concept_drift_score": window_analysis.get("drift_score", 0)
            }
            
        except Exception as e:
            logger.error(f"Error in concept drift detection: {str(e)}")
            return {"scan_type": "concept_drift", "error": str(e)}
    
    async def _scan_performance(self, request: RiskScanRequest) -> Dict[str, Any]:
        """Scan for performance degradation."""
        try:
            # Load historical performance data
            perf_history = self.performance_history.get(request.model_id, [])
            
            if not perf_history:
                # Generate synthetic performance history for demo
                perf_history = self._generate_synthetic_performance_history()
            
            # Performance trend analysis
            trend_analysis = self._analyze_performance_trends(perf_history)
            
            # Anomaly detection in performance
            anomaly_detection = self._detect_performance_anomalies(perf_history)
            
            # Calibration analysis
            calibration_analysis = self._analyze_model_calibration(perf_history)
            
            return {
                "scan_type": "performance",
                "history_length": len(perf_history),
                "trend_analysis": trend_analysis,
                "anomaly_detection": anomaly_detection,
                "calibration_analysis": calibration_analysis,
                "performance_degradation_score": trend_analysis.get("degradation_score", 0)
            }
            
        except Exception as e:
            logger.error(f"Error in performance scan: {str(e)}")
            return {"scan_type": "performance", "error": str(e)}
    
    async def _scan_security(self, request: RiskScanRequest) -> Dict[str, Any]:
        """Scan for security risks and adversarial inputs."""
        try:
            # Load current data for analysis
            current_data = await self._load_current_data(request)
            
            if current_data is None:
                # Generate synthetic data for demo
                current_data = self._generate_synthetic_security_data()
            
            # Adversarial input detection
            adversarial_detection = self._detect_adversarial_inputs(current_data)
            
            # Model poisoning detection
            poisoning_detection = self._detect_model_poisoning(current_data)
            
            # Outlier and anomaly detection
            outlier_detection = self._detect_data_outliers(current_data)
            
            return {
                "scan_type": "security",
                "samples_analyzed": len(current_data),
                "adversarial_detection": adversarial_detection,
                "poisoning_detection": poisoning_detection,
                "outlier_detection": outlier_detection,
                "security_risk_score": self._calculate_security_risk_score([
                    adversarial_detection.get("risk_score", 0),
                    poisoning_detection.get("risk_score", 0),
                    outlier_detection.get("risk_score", 0)
                ])
            }
            
        except Exception as e:
            logger.error(f"Error in security scan: {str(e)}")
            return {"scan_type": "security", "error": str(e)}
    
    def _detect_statistical_drift(self, ref_data: pd.DataFrame, curr_data: pd.DataFrame) -> Dict[str, Any]:
        """Detect statistical drift using statistical tests."""
        drift_scores = {}
        
        for column in ref_data.columns:
            if ref_data[column].dtype in ['int64', 'float64']:
                # Kolmogorov-Smirnov test for continuous variables
                ks_stat, ks_p_value = stats.ks_2samp(ref_data[column], curr_data[column])
                
                # Anderson-Darling test
                ad_stat, ad_critical, ad_significance = stats.anderson_ksamp(
                    [ref_data[column], curr_data[column]]
                )
                
                drift_scores[column] = {
                    "ks_statistic": float(ks_stat),
                    "ks_p_value": float(ks_p_value),
                    "anderson_statistic": float(ad_stat),
                    "drift_detected": ks_p_value < 0.05  # 5% significance level
                }
            else:
                # Chi-square test for categorical variables
                try:
                    ref_counts = ref_data[column].value_counts()
                    curr_counts = curr_data[column].value_counts()
                    
                    # Align categories
                    all_categories = list(set(ref_counts.index) | set(curr_counts.index))
                    ref_aligned = [ref_counts.get(cat, 0) for cat in all_categories]
                    curr_aligned = [curr_counts.get(cat, 0) for cat in all_categories]
                    
                    chi2_stat, chi2_p_value = stats.chisquare(ref_aligned, curr_aligned)
                    
                    drift_scores[column] = {
                        "chi2_statistic": float(chi2_stat),
                        "chi2_p_value": float(chi2_p_value),
                        "drift_detected": chi2_p_value < 0.05
                    }
                except Exception as e:
                    logger.warning(f"Error in categorical drift test for {column}: {e}")
                    drift_scores[column] = {"error": str(e)}
        
        # Calculate overall drift score
        drift_detected_count = sum(1 for score in drift_scores.values() if score.get("drift_detected", False))
        overall_score = drift_detected_count / len(drift_scores) if drift_scores else 0
        
        return {
            "feature_drift_scores": drift_scores,
            "overall_score": overall_score,
            "features_with_drift": drift_detected_count,
            "total_features": len(drift_scores)
        }
    
    def _detect_distribution_drift(self, ref_data: pd.DataFrame, curr_data: pd.DataFrame) -> Dict[str, Any]:
        """Detect distribution drift using multiple methods."""
        distribution_metrics = {}
        
        # Jensen-Shannon Divergence for distributions
        for column in ref_data.columns:
            if ref_data[column].dtype in ['int64', 'float64']:
                # Calculate JS divergence
                ref_dist, ref_edges = np.histogram(ref_data[column], bins=50, density=True)
                curr_dist, curr_edges = np.histogram(curr_data[column], bins=50, density=True)
                
                # Normalize distributions
                ref_dist = ref_dist / np.sum(ref_dist)
                curr_dist = curr_dist / np.sum(curr_dist)
                
                # JS Divergence (symmetric KL divergence)
                m = 0.5 * (ref_dist + curr_dist)
                js_div = 0.5 * stats.entropy(ref_dist, m) + 0.5 * stats.entropy(curr_dist, m)
                
                distribution_metrics[column] = {
                    "js_divergence": float(js_div),
                    "distribution_shift": "high" if js_div > 0.1 else "moderate" if js_div > 0.05 else "low"
                }
        
        # Overall distribution drift score
        if distribution_metrics:
            avg_js_div = np.mean([metrics["js_divergence"] for metrics in distribution_metrics.values()])
            overall_score = min(avg_js_div / 0.2, 1.0)  # Normalize to 0-1
        else:
            overall_score = 0
        
        return {
            "distribution_metrics": distribution_metrics,
            "overall_score": overall_score,
            "average_js_divergence": avg_js_div if distribution_metrics else 0
        }
    
    def _detect_feature_drift(self, ref_data: pd.DataFrame, curr_data: pd.DataFrame) -> Dict[str, Any]:
        """Detect feature-level drift using Isolation Forest."""
        try:
            # Combine reference and current data with labels
            ref_data_labeled = ref_data.copy()
            ref_data_labeled['is_current'] = 0
            
            curr_data_labeled = curr_data.copy()
            curr_data_labeled['is_current'] = 1
            
            combined_data = pd.concat([ref_data_labeled, curr_data_labeled], ignore_index=True)
            
            # Remove non-numeric columns for anomaly detection
            numeric_data = combined_data.select_dtypes(include=[np.number])
            
            # Detect anomalies using Isolation Forest
            isolation_forest = IsolationForest(contamination=0.1, random_state=42)
            anomalies = isolation_forest.fit_predict(numeric_data)
            
            # Calculate feature importance in anomaly detection
            anomaly_scores = isolation_forest.score_samples(numeric_data)
            
            feature_drift_scores = {}
            for i, column in enumerate(numeric_data.columns):
                # Calculate statistics for this feature
                ref_values = ref_data[column].values
                curr_values = curr_data[column].values
                
                # Statistical comparison
                mean_shift = abs(np.mean(curr_values) - np.mean(ref_values)) / (np.std(ref_values) + 1e-8)
                std_shift = abs(np.std(curr_values) - np.std(ref_values)) / (np.std(ref_values) + 1e-8)
                
                feature_drift_scores[column] = {
                    "mean_shift": float(mean_shift),
                    "std_shift": float(std_shift),
                    "combined_shift": float(mean_shift + std_shift)
                }
            
            overall_score = np.mean([score["combined_shift"] for score in feature_drift_scores.values()])
            
            return {
                "feature_drift_scores": feature_drift_scores,
                "overall_score": min(overall_score / 2.0, 1.0),  # Normalize
                "anomaly_count": np.sum(anomalies == -1),
                "total_samples": len(combined_data)
            }
            
        except Exception as e:
            logger.error(f"Error in feature drift detection: {str(e)}")
            return {"error": str(e)}
    
    def _analyze_sliding_windows(self, time_series_data: np.ndarray, window_size: int) -> Dict[str, Any]:
        """Analyze sliding windows for concept drift."""
        if len(time_series_data) < window_size:
            return {"drift_score": 0, "window_count": 0}
        
        window_results = []
        window_count = len(time_series_data) - window_size + 1
        
        for i in range(window_count):
            window = time_series_data[i:i + window_size]
            
            # Statistical properties of window
            mean = np.mean(window)
            std = np.std(window)
            skew = stats.skew(window)
            kurt = stats.kurtosis(window)
            
            # Check stationarity
            try:
                adf_stat, adf_p_value = adfuller(window)
                is_stationary = adf_p_value < 0.05
            except:
                is_stationary = True  # Default assumption
            
            window_results.append({
                "mean": float(mean),
                "std": float(std),
                "skew": float(skew),
                "kurtosis": float(kurt),
                "stationary": is_stationary,
                "adf_p_value": float(adf_p_value) if 'adf_p_value' in locals() else 1.0
            })
        
        # Calculate drift between consecutive windows
        drift_scores = []
        for i in range(1, len(window_results)):
            prev = window_results[i-1]
            curr = window_results[i]
            
            # Difference in means
            mean_diff = abs(curr["mean"] - prev["mean"]) / (abs(prev["mean"]) + 1e-8)
            
            # Difference in standard deviations
            std_diff = abs(curr["std"] - prev["std"]) / (prev["std"] + 1e-8)
            
            window_drift = mean_diff + std_diff
            drift_scores.append(window_drift)
        
        if drift_scores:
            avg_drift = np.mean(drift_scores)
            max_drift = np.max(drift_scores)
            drift_score = min(avg_drift / 0.5, 1.0)  # Normalize
        else:
            avg_drift = 0
            max_drift = 0
            drift_score = 0
        
        return {
            "window_count": window_count,
            "window_results": window_results[:10],  # Limit to first 10 for response size
            "average_drift": avg_drift,
            "maximum_drift": max_drift,
            "drift_score": drift_score,
            "windows_analyzed": len(window_results)
        }
    
    def _detect_change_points(self, time_series_data: np.ndarray) -> Dict[str, Any]:
        """Detect change points in time series."""
        try:
            # Simple change point detection using variance
            variance_windows = []
            window_size = max(10, len(time_series_data) // 20)
            
            for i in range(0, len(time_series_data), window_size):
                window = time_series_data[i:i + window_size]
                variance_windows.append(np.var(window))
            
            # Detect significant changes in variance
            change_points = []
            for i in range(1, len(variance_windows)):
                prev_var = variance_windows[i-1]
                curr_var = variance_windows[i]
                
                variance_change = abs(curr_var - prev_var) / (prev_var + 1e-8)
                
                if variance_change > 0.5:  # 50% change threshold
                    change_points.append({
                        "window_index": i,
                        "variance_before": prev_var,
                        "variance_after": curr_var,
                        "change_magnitude": variance_change
                    })
            
            return {
                "change_points_detected": len(change_points),
                "change_points": change_points,
                "variance_changes": variance_windows
            }
            
        except Exception as e:
            logger.error(f"Error in change point detection: {str(e)}")
            return {"error": str(e)}
    
    def _analyze_trends(self, time_series_data: np.ndarray) -> Dict[str, Any]:
        """Analyze trends in time series data."""
        try:
            # Linear trend analysis
            x = np.arange(len(time_series_data))
            slope, intercept, r_value, p_value, std_err = stats.linregress(x, time_series_data)
            
            # Trend strength
            trend_strength = r_value ** 2
            
            # Trend direction
            trend_direction = "increasing" if slope > 0 else "decreasing" if slope < 0 else "stable"
            
            # Moving average trend
            if len(time_series_data) >= 10:
                short_ma = np.mean(time_series_data[-10:])
                long_ma = np.mean(time_series_data)
                ma_trend = "increasing" if short_ma > long_ma else "decreasing"
            else:
                ma_trend = "stable"
            
            return {
                "linear_trend": {
                    "slope": float(slope),
                    "r_squared": float(trend_strength),
                    "p_value": float(p_value),
                    "direction": trend_direction
                },
                "moving_average_trend": {
                    "direction": ma_trend,
                    "short_term_avg": float(np.mean(time_series_data[-10:])) if len(time_series_data) >= 10 else None,
                    "long_term_avg": float(np.mean(time_series_data))
                },
                "trend_significance": "significant" if p_value < 0.05 else "not_significant"
            }
            
        except Exception as e:
            logger.error(f"Error in trend analysis: {str(e)}")
            return {"error": str(e)}
    
    def _analyze_performance_trends(self, perf_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze performance trends over time."""
        if len(perf_history) < 2:
            return {"degradation_score": 0, "trend": "insufficient_data"}
        
        try:
            # Extract performance metrics
            metrics = {}
            for metric_name in ["accuracy", "precision", "recall", "f1_score"]:
                values = [entry.get(metric_name, 0) for entry in perf_history if metric_name in entry]
                if len(values) >= 2:
                    # Calculate trend
                    x = np.arange(len(values))
                    slope, _, r_value, p_value, _ = stats.linregress(x, values)
                    
                    metrics[metric_name] = {
                        "current_value": values[-1],
                        "trend_slope": slope,
                        "r_squared": r_value ** 2,
                        "trend_significant": p_value < 0.05,
                        "degradation_detected": slope < -0.01  # 1% degradation threshold
                    }
            
            # Overall degradation score
            degradation_count = sum(1 for metric in metrics.values() if metric["degradation_detected"])
            degradation_score = degradation_count / len(metrics) if metrics else 0
            
            # Trend summary
            improving_trends = sum(1 for metric in metrics.values() if metric["trend_slope"] > 0)
            degrading_trends = sum(1 for metric in metrics.values() if metric["trend_slope"] < 0)
            
            return {
                "degradation_score": degradation_score,
                "trend_summary": {
                    "improving_metrics": improving_trends,
                    "degrading_metrics": degrading_trends,
                    "neutral_metrics": len(metrics) - improving_trends - degrading_trends
                },
                "metric_trends": metrics
            }
            
        except Exception as e:
            logger.error(f"Error in performance trend analysis: {str(e)}")
            return {"error": str(e)}
    
    def _detect_performance_anomalies(self, perf_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Detect anomalies in performance metrics."""
        if len(perf_history) < 5:
            return {"anomalies_detected": 0, "anomaly_score": 0}
        
        try:
            # Extract performance values
            performance_values = []
            for entry in perf_history:
                # Use accuracy as primary metric, or average of available metrics
                available_metrics = [entry.get(metric, 0) for metric in ["accuracy", "precision", "recall", "f1_score"] 
                                   if metric in entry and entry[metric] > 0]
                if available_metrics:
                    performance_values.append(np.mean(available_metrics))
            
            if len(performance_values) < 5:
                return {"anomalies_detected": 0, "anomaly_score": 0}
            
            # Use Z-score for anomaly detection
            mean_perf = np.mean(performance_values)
            std_perf = np.std(performance_values)
            
            anomalies = []
            for i, value in enumerate(performance_values):
                z_score = abs((value - mean_perf) / (std_perf + 1e-8))
                if z_score > 2:  # 2 standard deviations threshold
                    anomalies.append({
                        "index": i,
                        "value": value,
                        "z_score": z_score,
                        "type": "performance_spike" if value > mean_perf else "performance_drop"
                    })
            
            return {
                "anomalies_detected": len(anomalies),
                "anomaly_score": len(anomalies) / len(performance_values),
                "anomalies": anomalies,
                "performance_stats": {
                    "mean": mean_perf,
                    "std": std_perf,
                    "min": min(performance_values),
                    "max": max(performance_values)
                }
            }
            
        except Exception as e:
            logger.error(f"Error in performance anomaly detection: {str(e)}")
            return {"error": str(e)}
    
    def _analyze_model_calibration(self, perf_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze model calibration."""
        try:
            # Simple calibration analysis based on confidence vs accuracy
            calibration_data = []
            
            for entry in perf_history:
                if "confidence" in entry and "accuracy" in entry:
                    calibration_data.append({
                        "confidence": entry["confidence"],
                        "accuracy": entry["accuracy"]
                    })
            
            if len(calibration_data) < 5:
                return {"calibration_issue_detected": False, "calibration_score": 1.0}
            
            # Calculate calibration metrics
            confidences = [d["confidence"] for d in calibration_data]
            accuracies = [d["accuracy"] for d in calibration_data]
            
            # Expected Calibration Error (ECE) approximation
            n_bins = 10
            ece = 0
            
            for bin_idx in range(n_bins):
                bin_lower = bin_idx / n_bins
                bin_upper = (bin_idx + 1) / n_bins
                
                bin_confidences = [conf for conf in confidences if bin_lower <= conf < bin_upper]
                bin_accuracies = [acc for conf, acc in zip(confidences, accuracies) if bin_lower <= conf < bin_upper]
                
                if bin_confidences:
                    avg_confidence = np.mean(bin_confidences)
                    avg_accuracy = np.mean(bin_accuracies)
                    bin_size = len(bin_confidences)
                    
                    ece += (bin_size / len(calibration_data)) * abs(avg_confidence - avg_accuracy)
            
            calibration_issue_detected = ece > 0.1  # 10% ECE threshold
            calibration_score = max(0, 1 - ece)  # Higher score = better calibration
            
            return {
                "calibration_issue_detected": calibration_issue_detected,
                "calibration_score": calibration_score,
                "expected_calibration_error": ece,
                "calibration_summary": "well_calibrated" if ece < 0.05 else "poorly_calibrated"
            }
            
        except Exception as e:
            logger.error(f"Error in calibration analysis: {str(e)}")
            return {"error": str(e)}
    
    def _detect_adversarial_inputs(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Detect potential adversarial inputs."""
        try:
            # Use Isolation Forest to detect outliers that might be adversarial
            numeric_data = data.select_dtypes(include=[np.number])
            
            if numeric_data.empty:
                return {"adversarial_detected": False, "risk_score": 0}
            
            # Detect outliers
            iso_forest = IsolationForest(contamination=0.05, random_state=42)
            outlier_predictions = iso_forest.fit_predict(numeric_data)
            outlier_scores = iso_forest.decision_function(numeric_data)
            
            # Count potential adversarial inputs
            adversarial_count = np.sum(outlier_predictions == -1)
            adversarial_indices = np.where(outlier_predictions == -1)[0]
            
            # Calculate risk score based on outlier concentration
            risk_score = adversarial_count / len(data)
            
            return {
                "adversarial_detected": adversarial_count > 0,
                "adversarial_count": adversarial_count,
                "total_samples": len(data),
                "risk_score": risk_score,
                "outlier_indices": adversarial_indices[:10].tolist(),  # Limit response size
                "outlier_scores": outlier_scores[adversarial_indices[:10]].tolist() if adversarial_count > 0 else []
            }
            
        except Exception as e:
            logger.error(f"Error in adversarial input detection: {str(e)}")
            return {"error": str(e)}
    
    def _detect_model_poisoning(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Detect potential model poisoning attempts."""
        try:
            # Analyze data patterns that might indicate poisoning
            poisoning_indicators = []
            risk_score = 0
            
            # 1. Check for unusual feature correlations
            numeric_data = data.select_dtypes(include=[np.number])
            if not numeric_data.empty:
                corr_matrix = numeric_data.corr()
                high_correlations = []
                
                for i in range(len(corr_matrix.columns)):
                    for j in range(i+1, len(corr_matrix.columns)):
                        corr_value = abs(corr_matrix.iloc[i, j])
                        if corr_value > 0.95:  # Very high correlation
                            high_correlations.append({
                                "feature1": corr_matrix.columns[i],
                                "feature2": corr_matrix.columns[j],
                                "correlation": corr_value
                            })
                
                if high_correlations:
                    poisoning_indicators.append("unusually_high_feature_correlations")
                    risk_score += 0.3
            
            # 2. Check for duplicate or near-duplicate samples
            if len(data) > 1:
                # Simple duplicate detection
                duplicates = data.duplicated().sum()
                duplicate_ratio = duplicates / len(data)
                
                if duplicate_ratio > 0.1:  # More than 10% duplicates
                    poisoning_indicators.append("high_duplicate_samples")
                    risk_score += duplicate_ratio * 0.5
            
            # 3. Check for suspicious label distributions (if labels present)
            if 'label' in data.columns or 'target' in data.columns:
                label_col = 'label' if 'label' in data.columns else 'target'
                label_dist = data[label_col].value_counts()
                
                # Check for highly imbalanced labels
                label_ratios = label_dist / len(data)
                max_ratio = label_ratios.max()
                min_ratio = label_ratios.min()
                
                if max_ratio > 0.95:  # One class dominates
                    poisoning_indicators.append("suspicious_label_distribution")
                    risk_score += 0.4
            
            # Normalize risk score
            risk_score = min(risk_score, 1.0)
            
            return {
                "poisoning_detected": len(poisoning_indicators) > 2,
                "poisoning_indicators": poisoning_indicators,
                "risk_score": risk_score,
                "suspicious_samples": int(risk_score * len(data) * 0.1)  # Estimate
            }
            
        except Exception as e:
            logger.error(f"Error in model poisoning detection: {str(e)}")
            return {"error": str(e)}
    
    def _detect_data_outliers(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Detect data outliers using multiple methods."""
        try:
            numeric_data = data.select_dtypes(include=[np.number])
            
            if numeric_data.empty:
                return {"outliers_detected": 0, "risk_score": 0}
            
            outlier_detection_methods = {}
            overall_outlier_indices = set()
            
            # 1. Isolation Forest
            iso_forest = IsolationForest(contamination=0.05, random_state=42)
            iso_outliers = iso_forest.fit_predict(numeric_data)
            iso_indices = set(np.where(iso_outliers == -1)[0])
            overall_outlier_indices.update(iso_indices)
            outlier_detection_methods["isolation_forest"] = {
                "outlier_count": len(iso_indices),
                "outlier_ratio": len(iso_indices) / len(data)
            }
            
            # 2. Z-score method
            z_scores = np.abs(stats.zscore(numeric_data, axis=0))
            z_outliers = np.where(np.any(z_scores > 3, axis=1))[0]
            overall_outlier_indices.update(z_outliers)
            outlier_detection_methods["z_score"] = {
                "outlier_count": len(z_outliers),
                "outlier_ratio": len(z_outliers) / len(data)
            }
            
            # 3. IQR method
            Q1 = numeric_data.quantile(0.25)
            Q3 = numeric_data.quantile(0.75)
            IQR = Q3 - Q1
            iqr_outliers = set()
            
            for column in numeric_data.columns:
                lower_bound = Q1[column] - 1.5 * IQR[column]
                upper_bound = Q3[column] + 1.5 * IQR[column]
                column_outliers = set(np.where(
                    (numeric_data[column] < lower_bound) | (numeric_data[column] > upper_bound)
                )[0])
                iqr_outliers.update(column_outliers)
            
            overall_outlier_indices.update(iqr_outliers)
            outlier_detection_methods["iqr"] = {
                "outlier_count": len(iqr_outliers),
                "outlier_ratio": len(iqr_outliers) / len(data)
            }
            
            total_unique_outliers = len(overall_outlier_indices)
            risk_score = total_unique_outliers / len(data)
            
            return {
                "outliers_detected": total_unique_outliers,
                "total_samples": len(data),
                "risk_score": risk_score,
                "detection_methods": outlier_detection_methods,
                "consensus_outliers": list(overall_outlier_indices)[:10]  # Sample for response
            }
            
        except Exception as e:
            logger.error(f"Error in outlier detection: {str(e)}")
            return {"error": str(e)}
    
    def _calculate_risk_score(self, results: Dict[str, Any]) -> float:
        """Calculate overall risk score from scan results."""
        try:
            scan_type = results.get("scan_type", "")
            
            if scan_type == "data_drift":
                return results.get("overall_drift_score", 0)
            elif scan_type == "concept_drift":
                return results.get("concept_drift_score", 0)
            elif scan_type == "performance":
                return results.get("performance_degradation_score", 0)
            elif scan_type == "security":
                return results.get("security_risk_score", 0)
            else:
                return 0
                
        except Exception as e:
            logger.error(f"Error calculating risk score: {str(e)}")
            return 0
    
    def _detect_drift(self, results: Dict[str, Any], thresholds: Optional[Dict[str, float]]) -> bool:
        """Determine if drift is detected based on thresholds."""
        try:
            risk_score = self._calculate_risk_score(results)
            threshold = thresholds.get("risk_score", 0.5) if thresholds else 0.5
            return risk_score > threshold
        except Exception as e:
            logger.error(f"Error detecting drift: {str(e)}")
            return False
    
    def _generate_risk_alerts(self, results: Dict[str, Any], risk_score: float, 
                             thresholds: Optional[Dict[str, float]]) -> List[Dict[str, Any]]:
        """Generate risk alerts based on scan results."""
        alerts = []
        
        # Risk score alert
        if risk_score > 0.7:
            alerts.append({
                "type": "high_risk",
                "severity": "critical",
                "message": f"High risk score detected: {risk_score:.3f}",
                "risk_score": risk_score
            })
        elif risk_score > 0.5:
            alerts.append({
                "type": "moderate_risk",
                "severity": "high",
                "message": f"Moderate risk score: {risk_score:.3f}",
                "risk_score": risk_score
            })
        
        # Scan-specific alerts
        scan_type = results.get("scan_type", "")
        
        if scan_type == "data_drift":
            if results.get("overall_drift_score", 0) > 0.3:
                alerts.append({
                    "type": "data_drift",
                    "severity": "high",
                    "message": "Significant data drift detected across multiple features",
                    "drift_score": results.get("overall_drift_score", 0)
                })
        
        elif scan_type == "concept_drift":
            if results.get("concept_drift_score", 0) > 0.2:
                alerts.append({
                    "type": "concept_drift",
                    "severity": "high",
                    "message": "Concept drift detected in model behavior",
                    "drift_score": results.get("concept_drift_score", 0)
                })
        
        elif scan_type == "performance":
            if results.get("performance_degradation_score", 0) > 0.2:
                alerts.append({
                    "type": "performance_degradation",
                    "severity": "high",
                    "message": "Model performance degradation detected",
                    "degradation_score": results.get("performance_degradation_score", 0)
                })
        
        elif scan_type == "security":
            if results.get("security_risk_score", 0) > 0.1:
                alerts.append({
                    "type": "security_risk",
                    "severity": "high",
                    "message": "Potential security threats detected in input data",
                    "security_score": results.get("security_risk_score", 0)
                })
        
        return alerts
    
    def _generate_risk_recommendations(self, results: Dict[str, Any], 
                                     alerts: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations based on risk analysis."""
        recommendations = []
        scan_type = results.get("scan_type", "")
        
        # General recommendations
        recommendations.extend([
            "Regular monitoring and automated alerts for early detection",
            "Implement A/B testing for model updates",
            "Maintain comprehensive audit logs"
        ])
        
        # Scan-specific recommendations
        if scan_type == "data_drift":
            recommendations.extend([
                "Consider retraining model with recent data",
                "Implement adaptive learning algorithms",
                "Review data preprocessing and feature engineering"
            ])
            
        elif scan_type == "concept_drift":
            recommendations.extend([
                "Analyze business context for concept changes",
                "Implement online learning or incremental updates",
                "Consider ensemble methods for better stability"
            ])
            
        elif scan_type == "performance":
            recommendations.extend([
                "Review model architecture and hyperparameters",
                "Analyze feature importance and relevance",
                "Consider model ensemble or stacking approaches"
            ])
            
        elif scan_type == "security":
            recommendations.extend([
                "Implement input validation and sanitization",
                "Use adversarial training techniques",
                "Deploy robust outlier detection systems"
            ])
        
        # Alert-specific recommendations
        for alert in alerts:
            if alert["type"] == "high_risk":
                recommendations.extend([
                    "Immediate investigation required",
                    "Consider emergency model rollback",
                    "Alert senior stakeholders"
                ])
        
        return list(set(recommendations))  # Remove duplicates
    
    def _calculate_security_risk_score(self, scores: List[float]) -> float:
        """Calculate overall security risk score from multiple indicators."""
        return min(np.mean(scores), 1.0)
    
    def _load_reference_data(self, request: RiskScanRequest) -> Optional[pd.DataFrame]:
        """Load reference data for comparison."""
        if request.reference_data:
            return pd.DataFrame(request.reference_data)
        return None
    
    def _load_current_data(self, request: RiskScanRequest) -> Optional[pd.DataFrame]:
        """Load current data for analysis."""
        if request.current_data:
            return pd.DataFrame(request.current_data)
        return None
    
    def _load_time_series_data(self, request: RiskScanRequest) -> Optional[np.ndarray]:
        """Load time series data for concept drift analysis."""
        # In production: load from time-series database
        return None
    
    def _generate_synthetic_drift_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Generate synthetic data with drift for demo."""
        np.random.seed(42)
        
        # Reference data
        ref_data = pd.DataFrame({
            "feature_1": np.random.normal(0, 1, 1000),
            "feature_2": np.random.normal(0, 1, 1000),
            "feature_3": np.random.normal(0, 1, 1000),
            "target": np.random.choice([0, 1], 1000)
        })
        
        # Current data with drift
        curr_data = pd.DataFrame({
            "feature_1": np.random.normal(0.3, 1.2, 1000),  # Mean shift
            "feature_2": np.random.normal(0, 1.5, 1000),   # Variance increase
            "feature_3": np.random.normal(0.1, 1, 1000),
            "target": np.random.choice([0, 1], 1000)
        })
        
        return ref_data, curr_data
    
    def _generate_synthetic_timeseries(self) -> np.ndarray:
        """Generate synthetic time series for demo."""
        np.random.seed(42)
        n_points = 200
        
        # Generate time series with gradual drift
        time_series = []
        current_mean = 10
        
        for i in range(n_points):
            # Gradual drift in mean
            current_mean += np.random.normal(0, 0.1)
            
            # Add noise
            value = current_mean + np.random.normal(0, 1)
            time_series.append(value)
        
        return np.array(time_series)
    
    def _generate_synthetic_performance_history(self) -> List[Dict[str, Any]]:
        """Generate synthetic performance history for demo."""
        np.random.seed(42)
        
        performance_history = []
        base_accuracy = 0.85
        
        for i in range(50):
            # Simulate gradual performance degradation
            degradation = i * 0.002  # 0.2% degradation per period
            accuracy = max(0.7, base_accuracy - degradation + np.random.normal(0, 0.02))
            
            performance_history.append({
                "timestamp": i,
                "accuracy": accuracy,
                "precision": accuracy * 0.9 + np.random.normal(0, 0.01),
                "recall": accuracy * 0.85 + np.random.normal(0, 0.01),
                "f1_score": accuracy * 0.87 + np.random.normal(0, 0.01),
                "confidence": 0.8 + np.random.normal(0, 0.05)
            })
        
        return performance_history
    
    def _generate_synthetic_security_data(self) -> pd.DataFrame:
        """Generate synthetic data for security scanning."""
        np.random.seed(42)
        
        # Normal data
        normal_data = pd.DataFrame({
            "feature_1": np.random.normal(0, 1, 950),
            "feature_2": np.random.normal(0, 1, 950),
            "feature_3": np.random.normal(0, 1, 950),
            "is_outlier": 0
        })
        
        # Some outliers (potential adversarial inputs)
        outliers = pd.DataFrame({
            "feature_1": np.random.normal(5, 1, 50),  # Clear outliers
            "feature_2": np.random.normal(0, 1, 50),
            "feature_3": np.random.normal(0, 1, 50),
            "is_outlier": 1
        })
        
        return pd.concat([normal_data, outliers], ignore_index=True)
    
    async def _store_risk_results(self, results: Dict[str, Any]):
        """Store risk scan results."""
        try:
            # In production: store in time-series database
            logger.info(f"Stored risk scan results: {results['scan_id']}")
        except Exception as e:
            logger.error(f"Error storing risk results: {str(e)}")

# Initialize risk analyzer
risk_analyzer = RiskAnalyzer()

@app.post("/v1/risk/scan")
async def run_risk_scan(
    request: RiskScanRequest,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key),
    background_tasks: BackgroundTasks = None
):
    """Run risk scan."""
    try:
        # Validate request
        if not request.model_id or not request.scan_type:
            raise HTTPException(status_code=400, detail="model_id and scan_type are required")
        
        # Check tenant access to model
        # In production: verify tenant has access to this model
        
        # Run risk scan
        results = await risk_analyzer.run_risk_scan(request)
        
        # Audit log
        correlation_id = f"risk-scan-{int(time.time() * 1000000)}"
        
        append_audit_entry(
            tenant_id=tenant.id,
            action="risk_scan",
            model_id=request.model_id,
            correlator=correlation_id,
            meta={
                "scan_type": request.scan_type,
                "risk_score": results.get("risk_score", 0),
                "drift_detected": results.get("drift_detected", False)
            }
        )
        
        return RiskScanResponse(
            scan_id=results["scan_id"],
            status="completed",
            risk_score=results["risk_score"],
            drift_detected=results["drift_detected"],
            metrics=results["metrics"],
            alerts=results["alerts"],
            recommendations=results["recommendations"],
            timestamp=results["timestamp"]
        )
        
    except Exception as e:
        logger.error(f"Error running risk scan: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Risk scan failed: {str(e)}")

@app.get("/v1/risk/scan/{scan_id}/results")
async def get_risk_scan_results(
    scan_id: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get risk scan results."""
    # In production: retrieve from database
    return {
        "scan_id": scan_id,
        "status": "completed",
        "risk_score": 0.15,
        "drift_detected": False,
        "metrics": {"scan_type": "data_drift", "overall_drift_score": 0.15},
        "alerts": [],
        "recommendations": []
    }

@app.get("/v1/risk/metrics")
async def get_risk_metrics(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get risk monitoring metrics."""
    return {
        "total_scans": 0,
        "average_risk_score": 0.0,
        "active_alerts": 0,
        "drift_detections": 0,
        "monitoring_active": True
    }

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "risk_scanner",
        "version": "1.0.0",
        "timestamp": time.time()
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8003,
        reload=False,
        access_log=True
    )