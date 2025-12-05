"""
Shared authentication and authorization utilities for all compliance services.
"""
import os
import jwt
import logging
from typing import Optional, Dict, Any
from fastapi import HTTPException, Header, Depends
from pydantic import BaseModel
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

logger = logging.getLogger("shared.auth")

class Tenant(BaseModel):
    """Represents a tenant in the multi-tenant system."""
    id: str
    name: str
    tier: str
    region: str
    compliance_level: str

class AuthConfig:
    """Authentication configuration."""
    public_key_pem: bytes
    algorithm: str = "RS256"
    issuer: str = "compliance-platform"
    
def load_auth_config() -> AuthConfig:
    """Load authentication configuration from environment."""
    # In production, load from KMS/Secret Manager
    public_key_pem = os.getenv("PUBLIC_KEY_PEM", b"")
    if not public_key_pem:
        # Generate ephemeral keypair for demo
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        public_key = private_key.public_key()
        public_key_pem = public_key.public_key_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
    
    return AuthConfig(public_key_pem=public_key_pem)

def verify_jwt_token(token: str, config: AuthConfig) -> Dict[str, Any]:
    """Verify and decode JWT token."""
    try:
        payload = jwt.decode(
            token,
            config.public_key_pem,
            algorithms=[config.algorithm],
            issuer=config.issuer
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def require_api_key(x_api_key: Optional[str] = Header(None)) -> Tenant:
    """Require and validate API key from header."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="API key required")
    
    config = load_auth_config()
    payload = verify_jwt_token(x_api_key, config)
    
    tenant = Tenant(
        id=payload.get("tenant_id", ""),
        name=payload.get("tenant_name", "Unknown"),
        tier=payload.get("tier", "standard"),
        region=payload.get("region", "us-east-1"),
        compliance_level=payload.get("compliance_level", "basic")
    )
    
    logger.info(f"API access granted for tenant: {tenant.id}")
    return tenant

def require_compliance_level(required_level: str, tenant: Tenant):
    """Check if tenant has required compliance level."""
    level_priority = {
        "basic": 1,
        "intermediate": 2, 
        "advanced": 3,
        "enterprise": 4
    }
    
    tenant_level = level_priority.get(tenant.compliance_level, 0)
    required_level_num = level_priority.get(required_level, 0)
    
    if tenant_level < required_level_num:
        raise HTTPException(
            status_code=403, 
            detail=f"Required compliance level: {required_level}, available: {tenant.compliance_level}"
        )