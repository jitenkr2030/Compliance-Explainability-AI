"""
Database models and schemas for the compliance platform.
"""
from sqlalchemy import Column, String, DateTime, Integer, Float, Boolean, Text, JSON, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

Base = declarative_base()

class Tenant(Base):
    """Multi-tenant configuration."""
    __tablename__ = "tenants"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    tier = Column(String(50), nullable=False, default="standard")
    region = Column(String(100), nullable=False, default="us-east-1")
    compliance_level = Column(String(50), nullable=False, default="basic")
    api_key_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    models = relationship("Model", back_populates="tenant")

class Model(Base):
    """AI model registry."""
    __tablename__ = "models"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    name = Column(String(255), nullable=False)
    version = Column(String(100), nullable=False)
    framework = Column(String(50), nullable=False)  # sklearn, pytorch, tensorflow, etc.
    model_type = Column(String(100), nullable=False)  # classification, regression, etc.
    model_path = Column(Text, nullable=True)  # S3 path or local path
    model_metadata = Column(JSON, nullable=True)  # Model properties, performance metrics
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (Index("idx_model_tenant", "tenant_id"),)
    
    # Relationships
    tenant = relationship("Tenant", back_populates="models")
    explanations = relationship("Explanation", back_populates="model")
    bias_scans = relationship("BiasScan", back_populates="model")
    risk_scans = relationship("RiskScan", back_populates="model")

class Explanation(Base):
    """AI explanations storage."""
    __tablename__ = "explanations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id = Column(UUID(as_uuid=True), ForeignKey("models.id"), nullable=False)
    input_hash = Column(String(64), nullable=False)  # SHA-256 of input features
    method = Column(String(50), nullable=False)  # shap, lime, integrated_gradients
    explanation_data = Column(JSON, nullable=False)  # Feature contributions, importance scores
    text_explanation = Column(Text, nullable=True)  # Generated text summary
    latency_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    model = relationship("Model", back_populates="explanations")
    
    __table_args__ = (Index("idx_explanation_model", "model_id"),)

class BiasScan(Base):
    """Bias detection scan results."""
    __tablename__ = "bias_scans"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id = Column(UUID(as_uuid=True), ForeignKey("models.id"), nullable=False)
    protected_attribute = Column(String(100), nullable=False)  # e.g., age, gender, race
    dataset_name = Column(String(255), nullable=False)
    metrics = Column(JSON, nullable=False)  # Demographic parity, equal opportunity, etc.
    threshold = Column(Float, nullable=False)
    alert_triggered = Column(Boolean, default=False)
    scan_type = Column(String(50), default="batch")  # batch, real_time, scheduled
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    model = relationship("Model", back_populates="bias_scans")
    
    __table_args__ = (Index("idx_bias_scan_model", "model_id"),)

class RiskScan(Base):
    """Model risk and drift detection."""
    __tablename__ = "risk_scans"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id = Column(UUID(as_uuid=True), ForeignKey("models.id"), nullable=False)
    scan_type = Column(String(50), nullable=False)  # data_drift, concept_drift, performance
    metrics = Column(JSON, nullable=False)  # Drift scores, performance metrics
    thresholds = Column(JSON, nullable=True)  # Alert thresholds
    alerts = Column(JSON, nullable=True)  # Triggered alerts
    severity = Column(String(20), default="low")  # low, medium, high, critical
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    model = relationship("Model", back_populates="risk_scans")
    
    __table_args__ = (Index("idx_risk_scan_model", "model_id"),)

class ComplianceReport(Base):
    """Generated compliance reports."""
    __tablename__ = "compliance_reports"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    report_type = Column(String(100), nullable=False)  # rbi, sebi, gdpr, hipaa, etc.
    report_period_start = Column(DateTime, nullable=False)
    report_period_end = Column(DateTime, nullable=False)
    status = Column(String(50), default="generating")  # generating, completed, failed
    file_path = Column(Text, nullable=True)  # Path to generated report file
    summary = Column(Text, nullable=True)  # Executive summary
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    __table_args__ = (Index("idx_compliance_report_tenant", "tenant_id"),)

class DifferentialPrivacy(Base):
    """Differential Privacy budget tracking."""
    __tablename__ = "differential_privacy"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id = Column(UUID(as_uuid=True), ForeignKey("models.id"), nullable=False)
    operation_type = Column(String(100), nullable=False)  # training, inference, query
    epsilon_consumed = Column(Float, nullable=False)
    delta = Column(Float, nullable=False)
    sensitivity = Column(Float, nullable=False)
    mechanism = Column(String(100), nullable=False)  # gaussian, laplace, exponential
    additional_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (Index("idx_dp_model", "model_id"),)

class AuditLog(Base):
    """Immutable audit log entries."""
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hash = Column(String(64), nullable=False, unique=True)  # SHA-256 hash
    signature = Column(Text, nullable=False)  # Digital signature
    prev_hash = Column(String(64), nullable=True)  # Previous entry hash
    timestamp = Column(DateTime, nullable=False)
    tenant_id = Column(String(100), nullable=False)
    action = Column(String(100), nullable=False)
    model_id = Column(String(255), nullable=True)
    correlator = Column(String(100), nullable=False)
    user_id = Column(String(255), nullable=True)
    audit_metadata = Column(JSON, nullable=True)
    
    __table_args__ = (
        Index("idx_audit_hash", "hash"),
        Index("idx_audit_tenant", "tenant_id"),
        Index("idx_audit_timestamp", "timestamp"),
    )

# Pydantic schemas for API
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from uuid import UUID as PyUUID

class TenantCreate(BaseModel):
    name: str
    tier: str = "standard"
    region: str = "us-east-1"
    compliance_level: str = "basic"

class ModelCreate(BaseModel):
    name: str
    version: str
    framework: str
    model_type: str
    model_path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None  # Keep for backward compatibility in API schema

class ExplanationRequest(BaseModel):
    model_id: PyUUID
    input_features: Dict[str, Any]
    method: str = "shap"

class ExplanationResponse(BaseModel):
    id: PyUUID
    explanation_data: Dict[str, Any]
    text_explanation: Optional[str]
    latency_ms: Optional[int]

class BiasScanRequest(BaseModel):
    model_id: PyUUID
    protected_attribute: str
    dataset_name: str
    threshold: float = 0.8
    scan_type: str = "batch"

class RiskScanRequest(BaseModel):
    model_id: PyUUID
    scan_type: str  # data_drift, concept_drift, performance
    thresholds: Optional[Dict[str, float]] = None