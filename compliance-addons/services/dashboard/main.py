#!/usr/bin/env python3
"""
Compliance Dashboard Service
Web interface for compliance monitoring and reporting.
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import os
import json
import asyncio

from fastapi import FastAPI, Header, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import uvicorn

# UI Libraries
import pandas as pd
import plotly.graph_objs as go
import plotly.express as px
from plotly.utils import PlotlyJSONEncoder

from shared.auth import require_api_key, Tenant
from shared.audit import append_audit_entry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dashboard")

app = FastAPI(
    title="Compliance Dashboard",
    description="Web Dashboard for AI Compliance and Explainability",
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

# Static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Pydantic models
class ComplianceReportRequest(BaseModel):
    """Request for compliance report generation."""
    report_type: str  # rbi, sebi, gdpr, hipaa, comprehensive
    start_date: datetime
    end_date: datetime
    include_explanations: bool = True
    include_bias_scans: bool = True
    include_risk_assessments: bool = True

class ComplianceReportResponse(BaseModel):
    """Response for compliance report generation."""
    report_id: str
    status: str
    download_url: Optional[str] = None
    summary: Optional[Dict[str, Any]] = None

# Mock data generators for demo
def generate_mock_compliance_data():
    """Generate mock compliance data for demo dashboard."""
    return {
        "summary": {
            "total_models": 15,
            "active_models": 12,
            "total_explanations": 8456,
            "bias_alerts": 3,
            "risk_alerts": 2,
            "compliance_score": 0.87
        },
        "model_metrics": [
            {
                "model_id": "model-001",
                "model_name": "Credit Risk Model",
                "status": "active",
                "bias_score": 0.15,
                "risk_score": 0.23,
                "explanation_latency_ms": 145,
                "compliance_score": 0.92
            },
            {
                "model_id": "model-002", 
                "model_name": "Fraud Detection",
                "status": "active",
                "bias_score": 0.08,
                "risk_score": 0.12,
                "explanation_latency_ms": 98,
                "compliance_score": 0.95
            },
            {
                "model_id": "model-003",
                "model_name": "Loan Approval",
                "status": "warning",
                "bias_score": 0.45,
                "risk_score": 0.35,
                "explanation_latency_ms": 203,
                "compliance_score": 0.67
            }
        ],
        "bias_trends": {
            "dates": [(datetime.now() - timedelta(days=i)).isoformat() for i in range(30, 0, -1)],
            "scores": [0.15 + (0.05 * (1 if i % 7 < 2 else 0)) + (0.02 * (i % 3 == 0)) for i in range(30)]
        },
        "risk_trends": {
            "dates": [(datetime.now() - timedelta(days=i)).isoformat() for i in range(30, 0, -1)],
            "data_drift": [0.12 + (0.03 * (i % 5 == 0)) for i in range(30)],
            "concept_drift": [0.08 + (0.02 * (i % 7 == 0)) for i in range(30)],
            "performance": [0.10 + (0.01 * (i % 3 == 0)) for i in range(30)]
        },
        "explanation_metrics": {
            "method_distribution": {
                "SHAP": 65,
                "LIME": 25,
                "Integrated Gradients": 10
            },
            "average_latency": 150,
            "total_explanations": 8456
        },
        "recent_alerts": [
            {
                "id": "alert-001",
                "type": "bias_alert",
                "severity": "high",
                "message": "Bias threshold exceeded for protected attribute 'age' in model-003",
                "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
                "model_id": "model-003"
            },
            {
                "id": "alert-002", 
                "type": "risk_alert",
                "severity": "medium",
                "message": "Data drift detected in model-001",
                "timestamp": (datetime.now() - timedelta(hours=6)).isoformat(),
                "model_id": "model-001"
            },
            {
                "id": "alert-003",
                "type": "bias_alert",
                "severity": "low",
                "message": "Minor fairness deviation in model-002",
                "timestamp": (datetime.now() - timedelta(days=1)).isoformat(),
                "model_id": "model-002"
            }
        ]
    }

# Dashboard pages
@app.get("/", response_class=HTMLResponse)
async def dashboard_home(request: Request):
    """Main dashboard page."""
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/models")
async def models_page():
    """Models management page."""
    return HTMLResponse("""
    <html>
        <head><title>Models - Compliance Dashboard</title></head>
        <body>
            <h1>Model Management</h1>
            <p>Manage your AI models and their compliance status.</p>
            <a href="/">Back to Dashboard</a>
        </body>
    </html>
    """)

@app.get("/bias")
async def bias_page():
    """Bias detection page."""
    return HTMLResponse("""
    <html>
        <head><title>Bias Detection - Compliance Dashboard</title></head>
        <body>
            <h1>Bias Detection & Fairness</h1>
            <p>Monitor and analyze bias in your AI models.</p>
            <a href="/">Back to Dashboard</a>
        </body>
    </html>
    """)

@app.get("/risk")
async def risk_page():
    """Risk monitoring page."""
    return HTMLResponse("""
    <html>
        <head><title>Risk Monitoring - Compliance Dashboard</title></head>
        <body>
            <h1>Risk Monitoring & Drift Detection</h1>
            <p>Monitor model performance and detect data/concept drift.</p>
            <a href="/">Back to Dashboard</a>
        </body>
    </html>
    """)

@app.get("/reports")
async def reports_page():
    """Compliance reports page."""
    return HTMLResponse("""
    <html>
        <head><title>Reports - Compliance Dashboard</title></head>
        <body>
            <h1>Compliance Reports</h1>
            <p>Generate and view compliance reports for various regulations.</p>
            <a href="/">Back to Dashboard</a>
        </body>
    </html>
    """)

# API endpoints for dashboard data
@app.get("/api/dashboard/summary")
async def get_dashboard_summary(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get dashboard summary data."""
    try:
        # Generate mock data (in production: query from database)
        data = generate_mock_compliance_data()
        
        # Audit log
        append_audit_entry(
            tenant_id=tenant.id,
            action="dashboard_view",
            model_id="all",
            correlator=f"dashboard-{int(time.time())}",
            meta={"page": "dashboard_summary"}
        )
        
        return JSONResponse(data["summary"])
        
    except Exception as e:
        logger.error(f"Error getting dashboard summary: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to load dashboard summary")

@app.get("/api/dashboard/models")
async def get_models_data(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get models data for dashboard."""
    try:
        data = generate_mock_compliance_data()
        return JSONResponse(data["model_metrics"])
    except Exception as e:
        logger.error(f"Error getting models data: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to load models data")

@app.get("/api/dashboard/bias-trends")
async def get_bias_trends(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get bias trends for dashboard."""
    try:
        data = generate_mock_compliance_data()
        return JSONResponse(data["bias_trends"])
    except Exception as e:
        logger.error(f"Error getting bias trends: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to load bias trends")

@app.get("/api/dashboard/risk-trends")
async def get_risk_trends(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get risk trends for dashboard."""
    try:
        data = generate_mock_compliance_data()
        return JSONResponse(data["risk_trends"])
    except Exception as e:
        logger.error(f"Error getting risk trends: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to load risk trends")

@app.get("/api/dashboard/explanations")
async def get_explanation_metrics(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get explanation metrics."""
    try:
        data = generate_mock_compliance_data()
        return JSONResponse(data["explanation_metrics"])
    except Exception as e:
        logger.error(f"Error getting explanation metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to load explanation metrics")

@app.get("/api/dashboard/alerts")
async def get_recent_alerts(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get recent alerts."""
    try:
        data = generate_mock_compliance_data()
        return JSONResponse(data["recent_alerts"])
    except Exception as e:
        logger.error(f"Error getting alerts: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to load alerts")

# Compliance reporting endpoints
@app.post("/api/reports/generate")
async def generate_compliance_report(
    request: ComplianceReportRequest,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Generate compliance report."""
    try:
        # Validate request
        if request.start_date >= request.end_date:
            raise HTTPException(status_code=400, detail="Start date must be before end date")
        
        # Generate mock report ID
        report_id = f"report-{int(time.time())}"
        
        # Mock report generation
        report_data = {
            "report_id": report_id,
            "status": "completed",
            "period": {
                "start": request.start_date.isoformat(),
                "end": request.end_date.isoformat()
            },
            "summary": {
                "total_models": 12,
                "models_analyzed": 10,
                "total_explanations": 2847,
                "bias_scans": 45,
                "risk_assessments": 23,
                "compliance_violations": 2,
                "overall_score": 0.87
            },
            "recommendations": [
                "Review bias mitigation strategies for model-003",
                "Implement more frequent risk monitoring",
                "Update model documentation and audit trails"
            ],
            "compliance_frameworks": {
                "GDPR": {"score": 0.92, "status": "compliant"},
                "CCPA": {"score": 0.89, "status": "compliant"},
                "SOX": {"score": 0.78, "status": "minor_issues"},
                "Basel III": {"score": 0.85, "status": "compliant"}
            }
        }
        
        # Audit log
        append_audit_entry(
            tenant_id=tenant.id,
            action="report_generated",
            model_id="all",
            correlator=report_id,
            meta={
                "report_type": request.report_type,
                "period_start": request.start_date.isoformat(),
                "period_end": request.end_date.isoformat()
            }
        )
        
        return ComplianceReportResponse(
            report_id=report_id,
            status="completed",
            download_url=f"/api/reports/{report_id}/download",
            summary=report_data["summary"]
        )
        
    except Exception as e:
        logger.error(f"Error generating compliance report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")

@app.get("/api/reports/{report_id}")
async def get_report_status(
    report_id: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get compliance report status and data."""
    try:
        # In production: retrieve from database
        return {
            "report_id": report_id,
            "status": "completed",
            "generated_at": datetime.now().isoformat(),
            "file_path": f"/api/reports/{report_id}/download",
            "summary": {
                "total_models": 12,
                "compliance_score": 0.87,
                "critical_issues": 0,
                "medium_issues": 2,
                "low_issues": 5
            }
        }
    except Exception as e:
        logger.error(f"Error getting report status: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get report status")

@app.get("/api/reports/{report_id}/download")
async def download_report(
    report_id: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Download compliance report."""
    try:
        # Generate mock report content
        report_content = {
            "report_id": report_id,
            "title": f"Compliance Report - {datetime.now().strftime('%Y-%m-%d')}",
            "generated_at": datetime.now().isoformat(),
            "summary": {
                "total_models": 12,
                "models_analyzed": 10,
                "total_explanations": 2847,
                "bias_scans": 45,
                "risk_assessments": 23,
                "compliance_score": 0.87
            },
            "detailed_findings": [
                {
                    "model_id": "model-003",
                    "model_name": "Loan Approval Model",
                    "compliance_issues": [
                        {"type": "bias", "severity": "medium", "description": "Disparate impact ratio below 0.8 for age attribute"},
                        {"type": "documentation", "severity": "low", "description": "Model explanation documentation incomplete"}
                    ]
                }
            ],
            "recommendations": [
                "Implement bias mitigation techniques",
                "Enhance model documentation",
                "Increase monitoring frequency"
            ]
        }
        
        return JSONResponse(report_content)
        
    except Exception as e:
        logger.error(f"Error downloading report: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to download report")

# Chart data endpoints (for Plotly.js)
@app.get("/api/charts/bias-score-distribution")
async def get_bias_score_chart(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get bias score distribution chart data."""
    try:
        # Mock data for chart
        models = ["Credit Risk", "Fraud Detection", "Loan Approval", "Price Prediction", "Customer Churn"]
        bias_scores = [0.15, 0.08, 0.45, 0.12, 0.22]
        
        fig = go.Figure(data=[
            go.Bar(
                x=models,
                y=bias_scores,
                marker_color=['red' if score > 0.3 else 'orange' if score > 0.2 else 'green' for score in bias_scores],
                text=[f"{score:.2f}" for score in bias_scores],
                textposition='auto'
            )
        ])
        
        fig.update_layout(
            title="Model Bias Scores",
            xaxis_title="Models",
            yaxis_title="Bias Score",
            yaxis=dict(range=[0, 1]),
            template="plotly_white"
        )
        
        return JSONResponse(json.loads(fig.to_json()))
        
    except Exception as e:
        logger.error(f"Error generating bias chart: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to generate chart")

@app.get("/api/charts/compliance-timeline")
async def get_compliance_timeline_chart(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get compliance score timeline chart."""
    try:
        # Mock timeline data
        dates = [(datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(30, 0, -1)]
        scores = [0.82 + (0.02 * (1 if i % 3 == 0 else 0)) + (0.01 * (i % 5 == 0)) for i in range(30)]
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=dates,
            y=scores,
            mode='lines+markers',
            name='Compliance Score',
            line=dict(color='blue', width=2),
            marker=dict(size=6)
        ))
        
        fig.update_layout(
            title="Compliance Score Timeline",
            xaxis_title="Date",
            yaxis_title="Compliance Score",
            yaxis=dict(range=[0.7, 1.0]),
            template="plotly_white",
            showlegend=False
        )
        
        return JSONResponse(json.loads(fig.to_json()))
        
    except Exception as e:
        logger.error(f"Error generating timeline chart: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to generate chart")

@app.get("/api/charts/alert-severity")
async def get_alert_severity_chart(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get alert severity distribution chart."""
    try:
        # Mock alert data
        severity_data = {
            'Critical': 2,
            'High': 5,
            'Medium': 12,
            'Low': 8
        }
        
        fig = go.Figure(data=[
            go.Pie(
                labels=list(severity_data.keys()),
                values=list(severity_data.values()),
                hole=0.3,
                textinfo='label+percent',
                textposition='outside',
                marker_colors=['#FF6B6B', '#FFA07A', '#FFD93D', '#98D8C8']
            )
        ])
        
        fig.update_layout(
            title="Alert Severity Distribution",
            template="plotly_white"
        )
        
        return JSONResponse(json.loads(fig.to_json()))
        
    except Exception as e:
        logger.error(f"Error generating alert chart: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to generate chart")

# Admin and configuration endpoints
@app.get("/api/admin/audit-logs")
async def get_audit_logs(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key),
    limit: int = 100
):
    """Get audit logs for compliance."""
    try:
        # In production: query from audit log database
        logs = [
            {
                "timestamp": (datetime.now() - timedelta(hours=1)).isoformat(),
                "action": "explain_prediction",
                "model_id": "model-001",
                "user_id": "user@example.com",
                "details": "SHAP explanation generated for prediction"
            },
            {
                "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
                "action": "bias_scan",
                "model_id": "model-003",
                "user_id": "user@example.com",
                "details": "Bias scan completed with DI=0.73"
            }
        ]
        
        return JSONResponse(logs[:limit])
        
    except Exception as e:
        logger.error(f"Error getting audit logs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve audit logs")

@app.get("/api/admin/health")
async def get_system_health(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get system health status."""
    try:
        return {
            "status": "healthy",
            "services": {
                "xai_service": {"status": "healthy", "latency_ms": 145},
                "bias_service": {"status": "healthy", "last_scan": "2 hours ago"},
                "risk_service": {"status": "healthy", "last_scan": "1 hour ago"},
                "audit_service": {"status": "healthy", "entries_count": 12547}
            },
            "overall_score": 0.95,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting system health: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get system health")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "compliance_dashboard",
        "version": "1.0.0",
        "timestamp": time.time()
    }

# Static HTML for basic dashboard (fallback)
dashboard_html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Compliance Dashboard</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .header { background: #2c3e50; color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }
        .metrics-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 20px; }
        .metric-card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .metric-value { font-size: 2em; font-weight: bold; color: #2c3e50; }
        .metric-label { color: #7f8c8d; margin-top: 5px; }
        .charts-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }
        .chart-container { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .alerts-container { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .alert { padding: 10px; margin: 10px 0; border-left: 4px solid; border-radius: 4px; }
        .alert.critical { border-color: #e74c3c; background: #ffeaea; }
        .alert.high { border-color: #f39c12; background: #fff3e0; }
        .alert.medium { border-color: #f1c40f; background: #fffbf0; }
        .alert.low { border-color: #2ecc71; background: #f0fff4; }
        .status-indicator { display: inline-block; width: 12px; height: 12px; border-radius: 50%; margin-right: 8px; }
        .status.healthy { background: #2ecc71; }
        .status.warning { background: #f39c12; }
        .status.critical { background: #e74c3c; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🚀 AI Compliance & Explainability Dashboard</h1>
        <p>Enterprise-grade compliance monitoring for your AI models</p>
    </div>
    
    <div class="metrics-grid">
        <div class="metric-card">
            <div class="metric-value">15</div>
            <div class="metric-label">Total Models</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">8,456</div>
            <div class="metric-label">Explanations Generated</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">3</div>
            <div class="metric-label">Active Bias Alerts</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">87%</div>
            <div class="metric-label">Compliance Score</div>
        </div>
    </div>
    
    <div class="charts-grid">
        <div class="chart-container">
            <h3>Bias Score Distribution</h3>
            <div id="biasChart"></div>
        </div>
        <div class="chart-container">
            <h3>Alert Severity</h3>
            <div id="alertChart"></div>
        </div>
    </div>
    
    <div class="chart-container" style="margin-bottom: 20px;">
        <h3>Compliance Timeline</h3>
        <div id="timelineChart"></div>
    </div>
    
    <div class="alerts-container">
        <h3>Recent Alerts</h3>
        <div class="alert high">
            <span class="status-indicator status.warning"></span>
            <strong>Bias Alert:</strong> Threshold exceeded for protected attribute 'age' in Loan Approval Model
        </div>
        <div class="alert medium">
            <span class="status-indicator status.warning"></span>
            <strong>Risk Alert:</strong> Data drift detected in Credit Risk Model
        </div>
        <div class="alert low">
            <span class="status-indicator status.healthy"></span>
            <strong>Info:</strong> Bias scan completed successfully for Fraud Detection Model
        </div>
    </div>

    <script>
        // Bias Chart
        var biasData = [{
            x: ['Credit Risk', 'Fraud Detection', 'Loan Approval', 'Price Prediction', 'Customer Churn'],
            y: [0.15, 0.08, 0.45, 0.12, 0.22],
            type: 'bar',
            marker: {
                color: ['#2ecc71', '#2ecc71', '#e74c3c', '#2ecc71', '#f39c12']
            }
        }];
        var biasLayout = {
            title: '',
            xaxis: { title: 'Models' },
            yaxis: { title: 'Bias Score', range: [0, 1] }
        };
        Plotly.newPlot('biasChart', biasData, biasLayout);

        // Alert Chart
        var alertData = [{
            values: [2, 5, 12, 8],
            labels: ['Critical', 'High', 'Medium', 'Low'],
            type: 'pie',
            hole: 0.3
        }];
        var alertLayout = { title: '' };
        Plotly.newPlot('alertChart', alertData, alertLayout);

        // Timeline Chart
        var timelineData = [{
            x: Array.from({length: 30}, (_, i) => new Date(Date.now() - (29 - i) * 24 * 60 * 60 * 1000).toISOString().split('T')[0]),
            y: Array.from({length: 30}, () => 0.82 + Math.random() * 0.05),
            type: 'scatter',
            mode: 'lines+markers',
            line: { color: '#3498db' }
        }];
        var timelineLayout = {
            title: '',
            xaxis: { title: 'Date' },
            yaxis: { title: 'Compliance Score', range: [0.7, 1.0] }
        };
        Plotly.newPlot('timelineChart', timelineData, timelineLayout);
    </script>
</body>
</html>
"""

# Add the dashboard template
@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page():
    return HTMLResponse(dashboard_html)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8004,
        reload=False,
        access_log=True
    )