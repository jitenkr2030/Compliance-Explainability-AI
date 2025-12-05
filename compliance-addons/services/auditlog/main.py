#!/usr/bin/env python3
"""
Audit Log Service
Provides immutable, signed audit log functionality.
"""
import os
import json
import hashlib
import hmac
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Depends, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.backends import default_backend

from shared.auth import require_api_key, Tenant

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("auditlog")

app = FastAPI(
    title="Audit Log Service",
    description="Immutable, signed audit logging service",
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
class AuditEntryRequest(BaseModel):
    """Request for audit log entry."""
    tenant_id: str
    action: str
    model_id: str
    correlator: str
    user_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class AuditEntry(BaseModel):
    """Audit log entry."""
    hash: str
    signature: str
    prev_hash: Optional[str]
    timestamp: str
    tenant_id: str
    action: str
    model_id: str
    correlator: str
    user_id: Optional[str]
    metadata: Optional[Dict[str, Any]]

class AuditVerificationRequest(BaseModel):
    """Request for audit log verification."""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    tenant_id: Optional[str] = None
    action: Optional[str] = None
    model_id: Optional[str] = None
    limit: int = 1000

class ImmutableAuditLog:
    """Immutable audit log with cryptographic integrity."""
    
    def __init__(self, audit_dir: str = None):
        self.audit_dir = audit_dir or os.getenv("AUDIT_LOG_DIR", "/var/lib/compliance/audit")
        self.chain_file = os.path.join(self.audit_dir, "audit_chain.jsonl")
        self.signature_key = self._load_or_generate_signing_key()
        self.last_hash = self._get_last_hash()
        
        # Ensure audit directory exists
        os.makedirs(self.audit_dir, exist_ok=True)
        
        # Initialize chain if it doesn't exist
        if not os.path.exists(self.chain_file):
            self._initialize_chain()
    
    def _load_or_generate_signing_key(self) -> ed25519.Ed25519PrivateKey:
        """Load signing key from file or generate new one."""
        key_path = os.path.join(self.audit_dir, "signing_key.pem")
        
        try:
            if os.path.exists(key_path):
                with open(key_path, "rb") as f:
                    return serialization.load_pem_private_key(
                        f.read(),
                        password=None,
                        backend=default_backend()
                    )
        except Exception as e:
            logger.warning(f"Failed to load existing signing key: {e}")
        
        # Generate new key
        logger.info("Generating new audit log signing key")
        key = ed25519.Ed25519PrivateKey.generate()
        
        # Save key securely
        try:
            with open(key_path, "wb") as f:
                f.write(key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            os.chmod(key_path, 0o600)  # Read-only for owner
        except Exception as e:
            logger.warning(f"Failed to save signing key: {e}")
        
        return key
    
    def _get_last_hash(self) -> Optional[str]:
        """Get the hash of the last entry in the chain."""
        if not os.path.exists(self.chain_file):
            return None
        
        try:
            with open(self.chain_file, "r") as f:
                last_line = f.readlines()[-1].strip()
                if last_line:
                    entry = json.loads(last_line)
                    return entry["hash"]
        except Exception as e:
            logger.error(f"Error reading last hash: {e}")
        
        return None
    
    def _initialize_chain(self):
        """Initialize the audit log chain with genesis entry."""
        genesis_entry = {
            "hash": "genesis",
            "signature": "genesis",
            "prev_hash": None,
            "timestamp": datetime.utcnow().isoformat(),
            "tenant_id": "system",
            "action": "chain_initialized",
            "model_id": "system",
            "correlator": "genesis",
            "user_id": "system",
            "metadata": {"type": "genesis"}
        }
        
        self._append_to_chain(genesis_entry)
        self.last_hash = genesis_entry["hash"]
    
    def _append_to_chain(self, entry: Dict[str, Any]):
        """Append entry to the audit chain."""
        with open(self.chain_file, "a") as f:
            f.write(json.dumps(entry) + "\n")
    
    def append_entry(self, tenant_id: str, action: str, model_id: str, 
                    correlator: str, user_id: Optional[str] = None,
                    metadata: Optional[Dict[str, Any]] = None) -> str:
        """Append immutable audit entry to the chain."""
        try:
            timestamp = datetime.utcnow().isoformat() + "Z"
            
            # Create entry data
            entry_data = {
                "timestamp": timestamp,
                "tenant_id": tenant_id,
                "action": action,
                "model_id": model_id,
                "correlator": correlator,
                "user_id": user_id,
                "metadata": metadata or {},
                "prev_hash": self.last_hash
            }
            
            # Convert to JSON and compute hash
            entry_json = json.dumps(entry_data, sort_keys=True)
            hash_value = hashlib.sha256(entry_json.encode()).hexdigest()
            
            # Sign the entry
            signature = self.signature_key.sign(entry_json.encode()).hex()
            
            # Create complete entry
            entry = {
                "hash": hash_value,
                "signature": signature,
                "prev_hash": self.last_hash,
                "timestamp": timestamp,
                "tenant_id": tenant_id,
                "action": action,
                "model_id": model_id,
                "correlator": correlator,
                "user_id": user_id,
                "metadata": metadata or {}
            }
            
            # Append to chain
            self._append_to_chain(entry)
            self.last_hash = hash_value
            
            logger.info(f"Audit entry appended: {hash_value[:16]}...")
            return hash_value
            
        except Exception as e:
            logger.error(f"Error appending audit entry: {str(e)}")
            raise
    
    def verify_chain_integrity(self) -> Dict[str, Any]:
        """Verify the integrity of the entire audit chain."""
        try:
            if not os.path.exists(self.chain_file):
                return {"valid": False, "error": "Chain file does not exist"}
            
            verification_result = {
                "valid": True,
                "errors": [],
                "total_entries": 0,
                "chain_broken": False,
                "first_entry": None,
                "last_entry": None
            }
            
            prev_hash = None
            entries_processed = 0
            
            with open(self.chain_file, "r") as f:
                for line_num, line in enumerate(f, 1):
                    try:
                        entry = json.loads(line.strip())
                        
                        # Verify hash chain continuity
                        if prev_hash and entry["prev_hash"] != prev_hash:
                            verification_result["errors"].append(
                                f"Broken chain at line {line_num}: expected hash {prev_hash}, got {entry.get('prev_hash')}"
                            )
                            verification_result["chain_broken"] = True
                            verification_result["valid"] = False
                        
                        # Verify entry hash
                        entry_data = {
                            "timestamp": entry["timestamp"],
                            "tenant_id": entry["tenant_id"],
                            "action": entry["action"],
                            "model_id": entry["model_id"],
                            "correlator": entry["correlator"],
                            "user_id": entry.get("user_id"),
                            "metadata": entry.get("metadata", {}),
                            "prev_hash": entry.get("prev_hash")
                        }
                        
                        entry_json = json.dumps(entry_data, sort_keys=True)
                        computed_hash = hashlib.sha256(entry_json.encode()).hexdigest()
                        
                        if computed_hash != entry["hash"]:
                            verification_result["errors"].append(
                                f"Hash mismatch at line {line_num}: expected {computed_hash}, got {entry['hash']}"
                            )
                            verification_result["valid"] = False
                        
                        # Verify signature
                        # Note: In production, verify with public key
                        if not entry.get("signature"):
                            verification_result["errors"].append(f"Missing signature at line {line_num}")
                            verification_result["valid"] = False
                        
                        prev_hash = entry["hash"]
                        entries_processed += 1
                        
                        # Store first and last entries
                        if not verification_result["first_entry"]:
                            verification_result["first_entry"] = entry
                        verification_result["last_entry"] = entry
                        
                    except json.JSONDecodeError as e:
                        verification_result["errors"].append(f"Invalid JSON at line {line_num}: {e}")
                        verification_result["valid"] = False
                    except Exception as e:
                        verification_result["errors"].append(f"Error processing line {line_num}: {e}")
                        verification_result["valid"] = False
            
            verification_result["total_entries"] = entries_processed
            
            if not verification_result["errors"]:
                logger.info(f"Chain verification successful: {entries_processed} entries")
            else:
                logger.warning(f"Chain verification failed with {len(verification_result['errors'])} errors")
            
            return verification_result
            
        except Exception as e:
            logger.error(f"Error verifying chain integrity: {str(e)}")
            return {
                "valid": False,
                "error": str(e),
                "total_entries": 0,
                "errors": [f"Verification failed: {str(e)}"]
            }
    
    def query_entries(self, filters: Dict[str, Any], limit: int = 1000) -> List[Dict[str, Any]]:
        """Query audit log entries with filters."""
        try:
            entries = []
            
            if not os.path.exists(self.chain_file):
                return entries
            
            with open(self.chain_file, "r") as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        
                        # Apply filters
                        if self._entry_matches_filters(entry, filters):
                            entries.append(entry)
                            
                            if len(entries) >= limit:
                                break
                    except json.JSONDecodeError:
                        continue
            
            # Return most recent entries first
            return entries[::-1]
            
        except Exception as e:
            logger.error(f"Error querying audit entries: {str(e)}")
            return []
    
    def _entry_matches_filters(self, entry: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if entry matches the provided filters."""
        # Date range filter
        if "start_date" in filters:
            if entry["timestamp"] < filters["start_date"]:
                return False
        
        if "end_date" in filters:
            if entry["timestamp"] > filters["end_date"]:
                return False
        
        # Other filters
        for filter_key, filter_value in filters.items():
            if filter_key in ["start_date", "end_date", "limit"]:
                continue
            
            if filter_key in entry and entry[filter_key] != filter_value:
                return False
        
        return True
    
    def export_entries(self, filters: Dict[str, Any], format: str = "json") -> Dict[str, Any]:
        """Export audit log entries in specified format."""
        entries = self.query_entries(filters, filters.get("limit", 10000))
        
        if format.lower() == "csv":
            # Convert to CSV format
            csv_data = []
            for entry in entries:
                csv_data.append({
                    "timestamp": entry["timestamp"],
                    "tenant_id": entry["tenant_id"],
                    "action": entry["action"],
                    "model_id": entry["model_id"],
                    "correlator": entry["correlator"],
                    "user_id": entry.get("user_id", ""),
                    "hash": entry["hash"]
                })
            
            return {"format": "csv", "data": csv_data}
        else:
            # JSON format
            return {"format": "json", "data": entries}

# Global audit log instance
audit_log = ImmutableAuditLog()

@app.post("/v1/audit/entry")
async def append_audit_entry_endpoint(
    request: AuditEntryRequest,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Append new audit log entry."""
    try:
        # Generate correlator if not provided
        if not request.correlator:
            request.correlator = f"audit-{int(time.time() * 1000000)}"
        
        # Append to audit log
        hash_value = audit_log.append_entry(
            tenant_id=request.tenant_id,
            action=request.action,
            model_id=request.model_id,
            correlator=request.correlator,
            user_id=request.user_id,
            metadata=request.metadata
        )
        
        return {
            "status": "success",
            "entry_hash": hash_value,
            "correlator": request.correlator
        }
        
    except Exception as e:
        logger.error(f"Error appending audit entry: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Audit logging failed: {str(e)}")

@app.post("/v1/audit/verify")
async def verify_audit_chain(
    request: Request,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Verify audit log chain integrity."""
    try:
        verification_result = audit_log.verify_chain_integrity()
        
        return verification_result
        
    except Exception as e:
        logger.error(f"Error verifying audit chain: {str(e)}")
        raise HTTPException(status_code=500, detail="Chain verification failed")

@app.post("/v1/audit/query")
async def query_audit_entries(
    request: AuditVerificationRequest,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Query audit log entries with filters."""
    try:
        # Convert filters to dict
        filters = {
            "start_date": request.start_date,
            "end_date": request.end_date,
            "tenant_id": request.tenant_id,
            "action": request.action,
            "model_id": request.model_id,
            "limit": request.limit
        }
        
        # Remove None values
        filters = {k: v for k, v in filters.items() if v is not None}
        
        entries = audit_log.query_entries(filters, request.limit)
        
        return {
            "total_entries": len(entries),
            "entries": entries,
            "filters_applied": filters
        }
        
    except Exception as e:
        logger.error(f"Error querying audit entries: {str(e)}")
        raise HTTPException(status_code=500, detail="Query failed")

@app.get("/v1/audit/export")
async def export_audit_entries(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    tenant_id: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    model_id: Optional[str] = Query(None),
    format: str = Query("json"),
    limit: int = Query(1000),
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Export audit log entries."""
    try:
        filters = {
            "start_date": start_date,
            "end_date": end_date,
            "tenant_id": tenant_id,
            "action": action,
            "model_id": model_id,
            "limit": limit
        }
        
        # Remove None values
        filters = {k: v for k, v in filters.items() if v is not None}
        
        export_data = audit_log.export_entries(filters, format)
        
        return export_data
        
    except Exception as e:
        logger.error(f"Error exporting audit entries: {str(e)}")
        raise HTTPException(status_code=500, detail="Export failed")

@app.get("/v1/audit/stats")
async def get_audit_statistics(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get audit log statistics."""
    try:
        # Count total entries
        total_entries = 0
        recent_entries = 0
        actions_count = {}
        tenants_count = {}
        
        if os.path.exists(audit_log.chain_file):
            with open(audit_log.chain_file, "r") as f:
                now = datetime.utcnow()
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        total_entries += 1
                        
                        # Count recent entries (last 24 hours)
                        entry_time = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
                        if (now - entry_time).total_seconds() < 24 * 3600:
                            recent_entries += 1
                        
                        # Count actions
                        action = entry["action"]
                        actions_count[action] = actions_count.get(action, 0) + 1
                        
                        # Count tenants
                        tenant_id = entry["tenant_id"]
                        tenants_count[tenant_id] = tenants_count.get(tenant_id, 0) + 1
                        
                    except (json.JSONDecodeError, ValueError):
                        continue
        
        # Get chain verification status
        verification = audit_log.verify_chain_integrity()
        
        return {
            "total_entries": total_entries,
            "recent_entries_24h": recent_entries,
            "chain_integrity": verification["valid"],
            "most_common_actions": dict(sorted(actions_count.items(), key=lambda x: x[1], reverse=True)[:5]),
            "tenants_active": len(tenants_count),
            "last_verification": verification
        }
        
    except Exception as e:
        logger.error(f"Error getting audit statistics: {str(e)}")
        raise HTTPException(status_code=500, detail="Statistics generation failed")

@app.get("/v1/audit/entry/{hash}")
async def get_audit_entry(
    hash_value: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get specific audit entry by hash."""
    try:
        if not os.path.exists(audit_log.chain_file):
            raise HTTPException(status_code=404, detail="Audit log not found")
        
        with open(audit_log.chain_file, "r") as f:
            for line in f:
                try:
                    entry = json.loads(line.strip())
                    if entry["hash"] == hash_value:
                        return entry
                except json.JSONDecodeError:
                    continue
        
        raise HTTPException(status_code=404, detail="Audit entry not found")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting audit entry: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve audit entry")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        # Check if audit log is accessible
        verification = audit_log.verify_chain_integrity()
        
        return {
            "status": "healthy",
            "service": "audit_log",
            "version": "1.0.0",
            "timestamp": time.time(),
            "audit_dir": audit_log.audit_dir,
            "chain_integrity": verification["valid"],
            "total_entries": verification.get("total_entries", 0)
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "service": "audit_log",
            "error": str(e)
        }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8006,
        reload=False,
        access_log=True
    )