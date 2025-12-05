#!/usr/bin/env python3
"""
Differential Privacy Accounting Service
Tracks epsilon consumption and generates privacy proofs.
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import math

from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Differential Privacy libraries
from diffprivlib.mechanisms import LaplaceMechanism, GaussianMechanism
from diffprivlib.accounting import DPAccountant
import sqlite3

from shared.auth import require_api_key, Tenant
from shared.audit import append_audit_entry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dp_accounting")

app = FastAPI(
    title="Differential Privacy Accounting Service",
    description="Track and manage differential privacy budgets",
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
class DPRequest(BaseModel):
    """Request for differential privacy operation."""
    model_id: str
    operation_type: str  # training, inference, query
    epsilon: float
    delta: float = 1e-5
    sensitivity: float
    mechanism: str = "gaussian"  # gaussian, laplace, exponential
    noise_multiplier: Optional[float] = None
    additional_metadata: Optional[Dict[str, Any]] = None

class DPRecord(BaseModel):
    """Differential privacy record."""
    id: str
    model_id: str
    operation_type: str
    epsilon_consumed: float
    delta: float
    sensitivity: float
    mechanism: str
    timestamp: str
    remaining_budget: float

class DPProof(BaseModel):
    """Differential privacy proof artifact."""
    proof_id: str
    model_id: str
    proof_type: str  # training, inference, batch
    epsilon_used: float
    delta: float
    proof_data: Dict[str, Any]
    verification_code: str
    timestamp: str

class DifferentialPrivacyManager:
    """Manager for differential privacy budget tracking."""
    
    def __init__(self, db_path: str = "dp_accounting.db"):
        self.db_path = db_path
        self.init_database()
        self.default_epsilon_budget = 10.0  # Total epsilon budget per model
        self.default_delta = 1e-5
        self.accountant = DPAccountant()
    
    def init_database(self):
        """Initialize SQLite database for DP tracking."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS dp_records (
                id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                epsilon_consumed REAL NOT NULL,
                delta REAL NOT NULL,
                sensitivity REAL NOT NULL,
                mechanism TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                remaining_budget REAL NOT NULL,
                metadata TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS dp_budgets (
                model_id TEXT PRIMARY KEY,
                total_epsilon REAL NOT NULL,
                consumed_epsilon REAL DEFAULT 0,
                delta REAL NOT NULL,
                last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS dp_proofs (
                proof_id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                proof_type TEXT NOT NULL,
                epsilon_used REAL NOT NULL,
                delta REAL NOT NULL,
                proof_data TEXT NOT NULL,
                verification_code TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    async def track_dp_operation(self, request: DPRequest) -> Dict[str, Any]:
        """Track differential privacy operation and budget consumption."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Check current budget
            budget_info = self.get_current_budget(request.model_id)
            
            if budget_info["consumed_epsilon"] + request.epsilon > budget_info["total_epsilon"]:
                raise ValueError(f"Privacy budget exceeded. Available: {budget_info['total_epsilon'] - budget_info['consumed_epsilon']}, Requested: {request.epsilon}")
            
            # Record the operation
            record_id = f"dp-{int(time.time())}"
            remaining_budget = budget_info["total_epsilon"] - budget_info["consumed_epsilon"] - request.epsilon
            
            cursor.execute('''
                INSERT INTO dp_records 
                (id, model_id, operation_type, epsilon_consumed, delta, sensitivity, mechanism, remaining_budget, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                record_id,
                request.model_id,
                request.operation_type,
                request.epsilon,
                request.delta,
                request.sensitivity,
                request.mechanism,
                remaining_budget,
                json.dumps(request.additional_metadata or {})
            ))
            
            # Update budget consumption
            cursor.execute('''
                UPDATE dp_budgets 
                SET consumed_epsilon = consumed_epsilon + ?, last_updated = CURRENT_TIMESTAMP
                WHERE model_id = ?
            ''', (request.epsilon, request.model_id))
            
            conn.commit()
            conn.close()
            
            logger.info(f"DP operation tracked: {record_id} for model {request.model_id}")
            
            return {
                "record_id": record_id,
                "epsilon_consumed": request.epsilon,
                "remaining_budget": remaining_budget,
                "budget_utilization": (budget_info["consumed_epsilon"] + request.epsilon) / budget_info["total_epsilon"],
                "status": "success"
            }
            
        except Exception as e:
            logger.error(f"Error tracking DP operation: {str(e)}")
            raise
    
    def get_current_budget(self, model_id: str) -> Dict[str, Any]:
        """Get current privacy budget for model."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT total_epsilon, consumed_epsilon, delta
            FROM dp_budgets
            WHERE model_id = ?
        ''', (model_id,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            total_epsilon, consumed_epsilon, delta = result
            return {
                "total_epsilon": total_epsilon,
                "consumed_epsilon": consumed_epsilon,
                "remaining_budget": total_epsilon - consumed_epsilon,
                "delta": delta,
                "utilization_rate": consumed_epsilon / total_epsilon if total_epsilon > 0 else 0
            }
        else:
            # Initialize budget for new model
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO dp_budgets (model_id, total_epsilon, consumed_epsilon, delta)
                VALUES (?, ?, 0, ?)
            ''', (model_id, self.default_epsilon_budget, self.default_delta))
            conn.commit()
            conn.close()
            
            return {
                "total_epsilon": self.default_epsilon_budget,
                "consumed_epsilon": 0,
                "remaining_budget": self.default_epsilon_budget,
                "delta": self.default_delta,
                "utilization_rate": 0
            }
    
    async def generate_privacy_proof(self, model_id: str, proof_type: str) -> Dict[str, Any]:
        """Generate privacy proof artifact."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get all operations for this model
            cursor.execute('''
                SELECT operation_type, epsilon_consumed, delta, timestamp, mechanism
                FROM dp_records
                WHERE model_id = ?
                ORDER BY timestamp
            ''', (model_id,))
            
            operations = cursor.fetchall()
            
            if not operations:
                raise ValueError("No privacy operations found for this model")
            
            # Calculate total epsilon used
            total_epsilon = sum(op[1] for op in operations)
            
            # Generate proof data
            proof_data = {
                "model_id": model_id,
                "operations": [
                    {
                        "type": op[0],
                        "epsilon": op[1],
                        "delta": op[2],
                        "timestamp": op[3],
                        "mechanism": op[4]
                    } for op in operations
                ],
                "total_epsilon_used": total_epsilon,
                "privacy_accounting": self.accountant.privacy_loss(
                    epsilon=total_epsilon,
                    delta=max(op[2] for op in operations) if operations else self.default_delta
                )
            }
            
            # Generate verification code
            verification_code = self.generate_verification_code(proof_data)
            
            # Store proof
            proof_id = f"proof-{int(time.time())}"
            cursor.execute('''
                INSERT INTO dp_proofs 
                (proof_id, model_id, proof_type, epsilon_used, delta, proof_data, verification_code)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                proof_id,
                model_id,
                proof_type,
                total_epsilon,
                self.default_delta,
                json.dumps(proof_data),
                verification_code
            ))
            
            conn.commit()
            conn.close()
            
            return {
                "proof_id": proof_id,
                "proof_type": proof_type,
                "epsilon_used": total_epsilon,
                "delta": self.default_delta,
                "verification_code": verification_code,
                "proof_data": proof_data,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error generating privacy proof: {str(e)}")
            raise
    
    def generate_verification_code(self, proof_data: Dict[str, Any]) -> str:
        """Generate verification code for privacy proof."""
        # Simple hash-based verification
        import hashlib
        
        proof_string = json.dumps(proof_data, sort_keys=True)
        hash_object = hashlib.sha256(proof_string.encode())
        
        return hash_object.hexdigest()[:16]
    
    def verify_privacy_proof(self, proof_id: str, expected_code: str) -> bool:
        """Verify privacy proof authenticity."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT verification_code, proof_data
                FROM dp_proofs
                WHERE proof_id = ?
            ''', (proof_id,))
            
            result = cursor.fetchone()
            conn.close()
            
            if not result:
                return False
            
            stored_code, proof_data_json = result
            proof_data = json.loads(proof_data_json)
            generated_code = self.generate_verification_code(proof_data)
            
            return stored_code == expected_code == generated_code
            
        except Exception as e:
            logger.error(f"Error verifying privacy proof: {str(e)}")
            return False
    
    def get_dp_history(self, model_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get DP operations history for model."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, operation_type, epsilon_consumed, delta, sensitivity, mechanism, timestamp, remaining_budget
                FROM dp_records
                WHERE model_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (model_id, limit))
            
            records = []
            for row in cursor.fetchall():
                records.append({
                    "id": row[0],
                    "operation_type": row[1],
                    "epsilon_consumed": row[2],
                    "delta": row[3],
                    "sensitivity": row[4],
                    "mechanism": row[5],
                    "timestamp": row[6],
                    "remaining_budget": row[7]
                })
            
            conn.close()
            return records
            
        except Exception as e:
            logger.error(f"Error getting DP history: {str(e)}")
            return []

# Global DP manager
dp_manager = DifferentialPrivacyManager()

@app.post("/v1/dp/track")
async def track_dp_operation(
    request: DPRequest,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Track differential privacy operation."""
    try:
        # Validate request
        if request.epsilon <= 0:
            raise HTTPException(status_code=400, detail="Epsilon must be positive")
        
        if request.sensitivity <= 0:
            raise HTTPException(status_code=400, detail="Sensitivity must be positive")
        
        # Track operation
        result = await dp_manager.track_dp_operation(request)
        
        # Audit log
        correlation_id = f"dp-track-{int(time.time())}"
        append_audit_entry(
            tenant_id=tenant.id,
            action="dp_operation",
            model_id=request.model_id,
            correlator=correlation_id,
            meta={
                "operation_type": request.operation_type,
                "epsilon_consumed": request.epsilon,
                "mechanism": request.mechanism
            }
        )
        
        return {
            "status": "success",
            "result": result
        }
        
    except Exception as e:
        logger.error(f"Error tracking DP operation: {str(e)}")
        raise HTTPException(status_code=500, detail=f"DP tracking failed: {str(e)}")

@app.get("/v1/dp/budget/{model_id}")
async def get_privacy_budget(
    model_id: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get current privacy budget for model."""
    try:
        budget_info = dp_manager.get_current_budget(model_id)
        
        return {
            "model_id": model_id,
            "budget_info": budget_info
        }
        
    except Exception as e:
        logger.error(f"Error getting privacy budget: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get privacy budget")

@app.post("/v1/dp/proof/generate")
async def generate_privacy_proof(
    model_id: str,
    proof_type: str = "comprehensive",
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Generate privacy proof for model."""
    try:
        proof = await dp_manager.generate_privacy_proof(model_id, proof_type)
        
        # Audit log
        correlation_id = f"dp-proof-{int(time.time())}"
        append_audit_entry(
            tenant_id=tenant.id,
            action="dp_proof_generated",
            model_id=model_id,
            correlator=correlation_id,
            meta={
                "proof_type": proof_type,
                "epsilon_used": proof["epsilon_used"]
            }
        )
        
        return {
            "status": "success",
            "proof": proof
        }
        
    except Exception as e:
        logger.error(f"Error generating privacy proof: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Proof generation failed: {str(e)}")

@app.get("/v1/dp/proof/{proof_id}/verify")
async def verify_privacy_proof(
    proof_id: str,
    verification_code: str,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Verify privacy proof authenticity."""
    try:
        is_valid = dp_manager.verify_privacy_proof(proof_id, verification_code)
        
        return {
            "proof_id": proof_id,
            "verification_code": verification_code,
            "is_valid": is_valid,
            "verified_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error verifying privacy proof: {str(e)}")
        raise HTTPException(status_code=500, detail="Proof verification failed")

@app.get("/v1/dp/history/{model_id}")
async def get_dp_history(
    model_id: str,
    limit: int = 100,
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get DP operations history."""
    try:
        history = dp_manager.get_dp_history(model_id, limit)
        
        return {
            "model_id": model_id,
            "history": history,
            "total_operations": len(history)
        }
        
    except Exception as e:
        logger.error(f"Error getting DP history: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get DP history")

@app.get("/v1/dp/metrics")
async def get_dp_metrics(
    x_api_key: str = Header(None),
    tenant: Tenant = Depends(require_api_key)
):
    """Get differential privacy metrics."""
    try:
        # Calculate aggregate metrics
        conn = sqlite3.connect(dp_manager.db_path)
        cursor = conn.cursor()
        
        # Total epsilon consumed across all models
        cursor.execute('SELECT SUM(epsilon_consumed) FROM dp_records')
        total_epsilon = cursor.fetchone()[0] or 0
        
        # Number of models with DP tracking
        cursor.execute('SELECT COUNT(DISTINCT model_id) FROM dp_records')
        models_count = cursor.fetchone()[0] or 0
        
        # Recent operations (last 24 hours)
        cursor.execute('''
            SELECT COUNT(*) FROM dp_records 
            WHERE timestamp > datetime('now', '-1 day')
        ''')
        recent_operations = cursor.fetchone()[0] or 0
        
        # Budget utilization
        cursor.execute('SELECT SUM(consumed_epsilon) FROM dp_budgets')
        total_consumed = cursor.fetchone()[0] or 0
        
        cursor.execute('SELECT SUM(total_epsilon) FROM dp_budgets')
        total_budget = cursor.fetchone()[0] or 0
        
        utilization_rate = total_consumed / total_budget if total_budget > 0 else 0
        
        conn.close()
        
        return {
            "total_epsilon_consumed": total_epsilon,
            "models_with_dp_tracking": models_count,
            "recent_operations_24h": recent_operations,
            "overall_utilization_rate": utilization_rate,
            "average_budget_per_model": total_budget / models_count if models_count > 0 else 0
        }
        
    except Exception as e:
        logger.error(f"Error getting DP metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get DP metrics")

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "dp_accounting",
        "version": "1.0.0",
        "timestamp": time.time(),
        "database_path": dp_manager.db_path
    }

if __name__ == "__main__":
    import json
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8005,
        reload=False,
        access_log=True
    )