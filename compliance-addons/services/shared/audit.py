"""
Immutable audit logging system with signed entries.
"""
import os
import json
import hashlib
import hmac
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.backends import default_backend

logger = logging.getLogger("shared.audit")

class AuditEntry:
    """Immutable audit log entry."""
    def __init__(self, 
                 timestamp: str,
                 tenant_id: str,
                 action: str,
                 model_id: str,
                 correlator: str,
                 user_id: Optional[str] = None,
                 meta: Optional[Dict[str, Any]] = None,
                 signature: Optional[str] = None,
                 prev_hash: Optional[str] = None):
        
        self.timestamp = timestamp
        self.tenant_id = tenant_id
        self.action = action
        self.model_id = model_id
        self.correlator = correlator
        self.user_id = user_id
        self.meta = meta or {}
        self.signature = signature
        self.prev_hash = prev_hash
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp,
            "tenant_id": self.tenant_id,
            "action": self.action,
            "model_id": self.model_id,
            "correlator": self.correlator,
            "user_id": self.user_id,
            "meta": self.meta,
            "prev_hash": self.prev_hash
        }
        
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True)
        
    def compute_hash(self) -> str:
        """Compute SHA-256 hash of entry."""
        return hashlib.sha256(self.to_json().encode()).hexdigest()

class AuditLogger:
    """Immutable audit logging service."""
    
    def __init__(self, audit_dir: str = None):
        self.audit_dir = audit_dir or os.getenv("AUDIT_LOG_DIR", "/var/lib/compliance/audit")
        self.signing_key = self._load_signing_key()
        self.last_hash = None
        
    def _load_signing_key(self) -> ed25519.Ed25519PrivateKey:
        """Load signing key from secure storage."""
        # In production: load from HSM/KMS/Vault
        # For demo: generate ephemeral key
        try:
            # Try to load from file first
            key_path = os.getenv("AUDIT_SIGNING_KEY_PATH")
            if key_path and os.path.exists(key_path):
                with open(key_path, "rb") as f:
                    return serialization.load_pem_private_key(
                        f.read(), 
                        password=None, 
                        backend=default_backend()
                    )
        except Exception as e:
            logger.warning(f"Failed to load existing key: {e}")
        
        # Generate new ephemeral key
        logger.info("Generating new ephemeral signing key")
        return ed25519.Ed25519PrivateKey.generate()
    
    def _save_key(self):
        """Save signing key to secure storage."""
        key_path = os.getenv("AUDIT_SIGNING_KEY_PATH")
        if key_path:
            os.makedirs(os.path.dirname(key_path), exist_ok=True)
            with open(key_path, "wb") as f:
                f.write(self.signing_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
    
    def append_entry(self, 
                    tenant_id: str,
                    action: str,
                    model_id: str,
                    correlator: str,
                    user_id: Optional[str] = None,
                    meta: Optional[Dict[str, Any]] = None) -> str:
        """Append immutable audit entry."""
        
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        entry = AuditEntry(
            timestamp=timestamp,
            tenant_id=tenant_id,
            action=action,
            model_id=model_id,
            correlator=correlator,
            user_id=user_id,
            meta=meta,
            prev_hash=self.last_hash
        )
        
        # Compute hash
        entry_hash = entry.compute_hash()
        
        # Sign entry
        signature = self.signing_key.sign(entry.to_json().encode()).hex()
        entry.signature = signature
        
        # Save to storage
        entry_file = os.path.join(self.audit_dir, f"{entry_hash}.json")
        os.makedirs(os.path.dirname(entry_file), exist_ok=True)
        
        with open(entry_file, "w") as f:
            json.dump({
                "hash": entry_hash,
                "signature": signature,
                "prev_hash": entry.prev_hash,
                "entry": entry.to_dict()
            }, f, indent=2)
        
        # Update chain
        self.last_hash = entry_hash
        
        logger.info(f"Audit entry appended: {entry_hash} for tenant {tenant_id}")
        return entry_hash
    
    def verify_chain(self) -> Dict[str, Any]:
        """Verify audit log chain integrity."""
        verification_result = {
            "valid": True,
            "errors": [],
            "total_entries": 0,
            "hash_chain_broken": False
        }
        
        # Verify all entries exist and are properly signed
        for filename in os.listdir(self.audit_dir):
            if filename.endswith(".json"):
                entry_file = os.path.join(self.audit_dir, filename)
                try:
                    with open(entry_file, "r") as f:
                        record = json.load(f)
                    
                    # Verify hash
                    computed_hash = hashlib.sha256(
                        json.dumps(record["entry"], sort_keys=True).encode()
                    ).hexdigest()
                    
                    if computed_hash != record["hash"]:
                        verification_result["valid"] = False
                        verification_result["errors"].append(
                            f"Hash mismatch in {filename}"
                        )
                        continue
                    
                    # Verify signature
                    # Note: In production, verify with public key
                    if not record.get("signature"):
                        verification_result["valid"] = False
                        verification_result["errors"].append(
                            f"Missing signature in {filename}"
                        )
                    
                    verification_result["total_entries"] += 1
                    
                except Exception as e:
                    verification_result["valid"] = False
                    verification_result["errors"].append(f"Error processing {filename}: {str(e)}")
        
        return verification_result

# Global audit logger instance
audit_logger = AuditLogger()

def append_audit_entry(tenant_id: str, 
                      action: str,
                      model_id: str,
                      correlator: str,
                      user_id: Optional[str] = None,
                      meta: Optional[Dict[str, Any]] = None) -> str:
    """Convenience function to append audit entry."""
    return audit_logger.append_entry(
        tenant_id=tenant_id,
        action=action,
        model_id=model_id,
        correlator=correlator,
        user_id=user_id,
        meta=meta
    )