#!/usr/bin/env python3
"""
Explainable AI (XAI) Service
Provides per-prediction explanations using SHAP, LIME, and Integrated Gradients.
"""
import logging
import time
import asyncio
from typing import Dict, Any, Optional, List
import numpy as np

from fastapi import FastAPI, Header, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from shared.auth import require_api_key, Tenant
from shared.audit import append_audit_entry
from shared.models import ExplanationRequest, ExplanationResponse, get_db
from sqlalchemy.orm import Session

# Import new real-time and monitoring features
from shared.realtime_pipeline import publish_explanation_event
from shared.rate_limiting import rate_limiter
from shared.background_jobs import get_task_status, list_background_tasks

# XAI libraries
import shap
import lime
import lime.lime_tabular
from sklearn.model_selection import train_test_split
import pandas as pd

# Import explainer implementations
from .explainer import ModelExplainer
from .explanation_types import ExplanationResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("xai")

app = FastAPI(
    title="XAI Service",
    description="Explainable AI Service - Provides model explanations using SHAP, LIME, and Integrated Gradients",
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

class ExplanationRequest(BaseModel):
    """Request model for explanation API."""
    model_id: str
    input_features: Dict[str, Any]
    explain_method: str = "shap"
    explainer_config: Optional[Dict[str, Any]] = None

class BatchExplanationRequest(BaseModel):
    """Batch explanation request."""
    model_id: str
    input_features_list: List[Dict[str, Any]]
    explain_method: str = "shap"
    explainer_config: Optional[Dict[str, Any]] = None

class ExplanationResponse(BaseModel):
    """Response model for explanation API."""
    explanation: ExplanationResult
    explanation_id: str
    latency_ms: int
    metadata: Dict[str, Any] = {}

# Dependency to get database session
def get_db_session():
    db = get_db()
    try:
        yield db
    finally:
        db.close()

# Explainer cache for performance
_explainer_cache: Dict[str, ModelExplainer] = {}

@app.post("/v1/explain")
async def explain_instance(
    req: ExplanationRequest,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key),
    db: Session = Depends(get_db_session)
):
    """Generate explanation for single prediction."""
    start_time = time.time()
    correlation_id = f"explain-{int(time.time() * 1000000)}"
    
    try:
        # Check rate limits
        rate_limit_check = await rate_limiter.check_rate_limit(
            tenant_id=tenant.id,
            endpoint="/v1/explain"
        )
        
        if not rate_limit_check["allowed"]:
            logger.warning(f"Rate limit exceeded for tenant {tenant.id}")
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "Rate limit exceeded",
                    "limit": rate_limit_check["limit"],
                    "reset_time": rate_limit_check["reset_time"]
                }
            )
        
        # Validate request
        if not req.model_id:
            raise HTTPException(status_code=400, detail="model_id is required")
        
        if not req.input_features:
            raise HTTPException(status_code=400, detail="input_features is required")
        
        # Check tenant access to model
        # In production: verify tenant has access to this model
        
        # Get or create explainer
        explainer_key = f"{tenant.id}:{req.model_id}:{req.explain_method}"
        
        if explainer_key not in _explainer_cache:
            explainer = ModelExplainer(
                model_id=req.model_id,
                explain_method=req.explain_method,
                config=req.explainer_config or {}
            )
            _explainer_cache[explainer_key] = explainer
        else:
            explainer = _explainer_cache[explainer_key]
        
        # Generate explanation
        explanation_result = await explainer.explain(
            input_features=req.input_features,
            tenant_id=tenant.id
        )
        
        latency_ms = int((time.time() - start_time) * 1000)
        
        # Store explanation in database (async)
        explanation_id = str(correlation_id)
        
        # Publish real-time event
        await publish_explanation_event(
            model_id=req.model_id,
            tenant_id=tenant.id,
            explanation_data={
                "method": req.explain_method,
                "latency_ms": latency_ms,
                "input_features_hash": hash(str(req.input_features)),
                "explanation_id": explanation_id,
                "status": "completed"
            },
            correlation_id=correlation_id
        )
        
        # Increment rate limit usage
        await rate_limiter.increment_usage(
            tenant_id=tenant.id,
            endpoint="/v1/explain"
        )
        
        # Audit log
        append_audit_entry(
            tenant_id=tenant.id,
            action="explain_prediction",
            model_id=req.model_id,
            correlator=correlation_id,
            user_id=tenant.id,
            meta={
                "method": req.explain_method,
                "latency_ms": latency_ms,
                "input_features_hash": hash(str(req.input_features)),
                "rate_limit_check": rate_limit_check
            }
        )
        
        return ExplanationResponse(
            explanation=explanation_result,
            explanation_id=explanation_id,
            latency_ms=latency_ms,
            metadata={
                "method": req.explain_method,
                "model_id": req.model_id,
                "tenant_id": tenant.id,
                "rate_limited": rate_limit_check["allowed"]
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating explanation: {str(e)}", exc_info=True)
        
        # Publish failure event for monitoring
        await publish_explanation_event(
            model_id=req.model_id or "unknown",
            tenant_id=tenant.id,
            explanation_data={
                "error": str(e),
                "status": "failed",
                "latency_ms": int((time.time() - start_time) * 1000)
            },
            correlation_id=correlation_id
        )
        
        raise HTTPException(status_code=500, detail=f"Explanation failed: {str(e)}")

@app.post("/v1/explain/batch")
async def explain_batch(
    req: BatchExplanationRequest,
    background_tasks: BackgroundTasks,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key),
    db: Session = Depends(get_db_session)
):
    """Generate explanations for batch of predictions."""
    start_time = time.time()
    correlation_id = f"batch-{int(time.time() * 1000000)}"
    
    try:
        # Validate request
        if not req.input_features_list:
            raise HTTPException(status_code=400, detail="input_features_list cannot be empty")
        
        if len(req.input_features_list) > 1000:  # Limit batch size
            raise HTTPException(status_code=400, detail="Batch size cannot exceed 1000")
        
        # Create background task for batch processing
        background_tasks.add_task(
            process_batch_explanation,
            tenant.id,
            req.model_id,
            req.input_features_list,
            req.explain_method,
            req.explainer_config or {},
            correlation_id,
            x_api_key
        )
        
        latency_ms = int((time.time() - start_time) * 1000)
        
        return {
            "batch_id": correlation_id,
            "status": "processing",
            "estimated_completion": f"PT{len(req.input_features_list) * 5}S",  # 5 seconds per explanation
            "latency_ms": latency_ms
        }
        
    except Exception as e:
        logger.error(f"Error starting batch explanation: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Batch explanation failed: {str(e)}")

@app.get("/v1/explain/batch/{batch_id}/status")
async def get_batch_status(
    batch_id: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get status of batch explanation."""
    # In production: check Redis queue or task database
    # For demo: simulate status
    return {
        "batch_id": batch_id,
        "status": "completed",  # simulated
        "progress": 100,
        "total_explanations": 0,
        "completed_explanations": 0,
        "failed_explanations": 0,
        "download_url": f"/v1/explain/batch/{batch_id}/download"
    }

# Enhanced monitoring endpoints
@app.get("/v1/monitoring/rate-limits")
async def get_rate_limit_status(
    tenant: Tenant = Depends(require_api_key)
):
    """Get current rate limit status for tenant."""
    try:
        usage_stats = await rate_limiter.get_usage_stats(
            tenant_id=tenant.id,
            endpoint="/v1/explain"
        )
        
        return {
            "tenant_id": tenant.id,
            "rate_limit_status": usage_stats,
            "timestamp": time.time()
        }
    except Exception as e:
        logger.error(f"Failed to get rate limit status: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve rate limit status")

@app.get("/v1/monitoring/realtime-events")
async def get_recent_events(
    limit: int = 50,
    tenant: Tenant = Depends(require_api_key)
):
    """Get recent real-time events."""
    try:
        events = await pipeline.get_model_events(count=limit)
        
        # Filter events for current tenant
        tenant_events = [
            event for event in events 
            if event.get("tenant_id") == tenant.id
        ]
        
        return {
            "tenant_id": tenant.id,
            "events": tenant_events[-limit:],
            "total_count": len(tenant_events),
            "timestamp": time.time()
        }
    except Exception as e:
        logger.error(f"Failed to get real-time events: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve events")

@app.get("/v1/monitoring/tasks")
async def get_background_tasks(
    tenant: Tenant = Depends(require_api_key)
):
    """Get status of background tasks."""
    try:
        all_tasks = list_background_tasks()
        
        # Filter tasks for current tenant
        tenant_tasks = [
            task for task in all_tasks 
            if task.get("tenant_id") == tenant.id
        ]
        
        return {
            "tenant_id": tenant.id,
            "tasks": tenant_tasks,
            "timestamp": time.time()
        }
    except Exception as e:
        logger.error(f"Failed to get background tasks: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve tasks")

@app.post("/v1/monitoring/schedule-drift-detection")
async def schedule_drift_detection(
    model_id: str,
    scan_type: str = "data_drift",
    tenant: Tenant = Depends(require_api_key)
):
    """Schedule automated drift detection."""
    try:
        from shared.background_jobs import submit_drift_detection_task
        
        task_info = await submit_drift_detection_task(
            model_id=model_id,
            tenant_id=tenant.id,
            scan_type=scan_type
        )
        
        return {
            "task_id": task_info["task_id"],
            "status": task_info["status"],
            "estimated_duration": task_info["estimated_duration"],
            "timestamp": time.time()
        }
    except Exception as e:
        logger.error(f"Failed to schedule drift detection: {e}")
        raise HTTPException(status_code=500, detail="Failed to schedule drift detection")

@app.get("/health")
async def health_check():
    """Enhanced health check endpoint."""
    try:
        # Check Redis connection
        pipeline_status = "connected" if pipeline.redis else "disconnected"
        
        # Check rate limiter
        rate_limiter_status = "connected" if rate_limiter.redis else "disconnected"
        
        return {
            "status": "healthy",
            "service": "xai",
            "version": "1.0.0",
            "timestamp": time.time(),
            "explainer_cache_size": len(_explainer_cache),
            "real_time_pipeline": pipeline_status,
            "rate_limiter": rate_limiter_status
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "xai",
            "error": str(e),
            "timestamp": time.time()
        }

@app.get("/metrics")
async def get_enhanced_metrics():
    """Enhanced service metrics for monitoring."""
    try:
        # This would integrate with actual metrics storage
        return {
            "service": "xai",
            "timestamp": time.time(),
            "explainer_cache_size": len(_explainer_cache),
            "real_time_events": "active",
            "rate_limiting": "active",
            "background_jobs": "active"
        }
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve metrics")

async def process_batch_explanation(
    tenant_id: str,
    model_id: str,
    input_features_list: List[Dict[str, Any]],
    explain_method: str,
    config: Dict[str, Any],
    correlation_id: str,
    api_key: str
):
    """Background task to process batch explanations."""
    logger.info(f"Starting batch explanation {correlation_id} for {len(input_features_list)} inputs")
    
    try:
        # Process in smaller chunks to avoid memory issues
        chunk_size = 10
        for i in range(0, len(input_features_list), chunk_size):
            chunk = input_features_list[i:i + chunk_size]
            
            for features in chunk:
                try:
                    # Generate explanation for each input
                    explainer = ModelExplainer(
                        model_id=model_id,
                        explain_method=explain_method,
                        config=config
                    )
                    
                    result = await explainer.explain(
                        input_features=features,
                        tenant_id=tenant_id
                    )
                    
                    # Store result (would go to database or file storage)
                    # ... implementation here
                    
                except Exception as e:
                    logger.error(f"Error processing explanation in batch: {str(e)}")
        
        # Audit log completion
        append_audit_entry(
            tenant_id=tenant_id,
            action="batch_explain",
            model_id=model_id,
            correlator=correlation_id,
            meta={
                "method": explain_method,
                "total_inputs": len(input_features_list),
                "status": "completed"
            }
        )
        
        logger.info(f"Batch explanation {correlation_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Batch explanation {correlation_id} failed: {str(e)}")
        
        # Audit log failure
        append_audit_entry(
            tenant_id=tenant_id,
            action="batch_explain",
            model_id=model_id,
            correlator=correlation_id,
            meta={
                "method": explain_method,
                "total_inputs": len(input_features_list),
                "status": "failed",
                "error": str(e)
            }
        )

# Service startup initialization
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("Starting XAI Service with enhanced monitoring...")
    
    try:
        # Initialize real-time pipeline
        await pipeline.connect()
        logger.info("Real-time pipeline initialized")
        
        # Initialize rate limiter
        await rate_limiter.connect()
        logger.info("Rate limiter initialized")
        
        # Set up some default tenant configurations
        rate_limiter.set_tenant_config("default-tenant", "starter")
        rate_limiter.set_tenant_config("enterprise-tenant", "enterprise")
        
        logger.info("XAI Service startup completed successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        # Service can still run without real-time features

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down XAI Service...")
    
    try:
        if pipeline.redis:
            await pipeline.cleanup()
        if rate_limiter.redis:
            await rate_limiter.redis.close()
        logger.info("XAI Service shutdown completed")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,
        reload=False,  # Set to True in development
        access_log=True
    )