"""
Model Registry Integration for MLflow, Kubeflow, and SageMaker.
Provides unified interface for model lifecycle management.
"""
import asyncio
import json
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import aiohttp
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger("shared.model_registry")

class ModelRegistryInterface(ABC):
    """Abstract interface for model registry operations."""
    
    @abstractmethod
    async def register_model(self, name: str, version: str, metadata: Dict[str, Any]) -> str:
        """Register a model in the registry."""
        pass
    
    @abstractmethod
    async def get_model(self, name: str, version: str) -> Dict[str, Any]:
        """Get model information from registry."""
        pass
    
    @abstractmethod
    async def list_models(self) -> List[Dict[str, Any]]:
        """List all models in registry."""
        pass
    
    @abstractmethod
    async def get_model_artifacts(self, name: str, version: str) -> Dict[str, str]:
        """Get model artifact paths."""
        pass

class MLflowRegistry(ModelRegistryInterface):
    """MLflow model registry integration."""
    
    def __init__(self, tracking_uri: str, registry_uri: str = None):
        self.tracking_uri = tracking_uri
        self.registry_uri = registry_uri or tracking_uri
        
    async def register_model(self, name: str, version: str, metadata: Dict[str, Any]) -> str:
        """Register model in MLflow registry."""
        try:
            # This would typically use the MLflow REST API or client
            # For demo purposes, we'll simulate the registration
            model_id = f"mlflow_{name}_{version}"
            
            logger.info(f"MLflow: Registered model {name} version {version}")
            return model_id
            
        except Exception as e:
            logger.error(f"MLflow registration failed: {e}")
            raise
    
    async def get_model(self, name: str, version: str) -> Dict[str, Any]:
        """Get model from MLflow registry."""
        try:
            # Simulate MLflow model retrieval
            model_info = {
                "name": name,
                "version": version,
                "status": "READY",
                "model_id": f"mlflow_{name}_{version}",
                "created_at": datetime.utcnow().isoformat(),
                "stage": "Production",
                "tags": {
                    "framework": "scikit-learn",
                    "model_type": "classification"
                }
            }
            
            logger.info(f"MLflow: Retrieved model {name} version {version}")
            return model_info
            
        except Exception as e:
            logger.error(f"MLflow model retrieval failed: {e}")
            raise
    
    async def list_models(self) -> List[Dict[str, Any]]:
        """List models from MLflow registry."""
        # Simulate listing models
        models = [
            {
                "name": "credit_scoring_model",
                "latest_version": "1.2.0",
                "stage": "Production",
                "status": "READY"
            },
            {
                "name": "fraud_detection_model", 
                "latest_version": "2.1.0",
                "stage": "Staging",
                "status": "READY"
            }
        ]
        
        logger.info(f"MLflow: Listed {len(models)} models")
        return models
    
    async def get_model_artifacts(self, name: str, version: str) -> Dict[str, str]:
        """Get model artifact paths."""
        artifacts = {
            "model_path": f"s3://mlflow-artifacts/{name}/{version}/model",
            "metrics_path": f"s3://mlflow-artifacts/{name}/{version}/metrics.json",
            "params_path": f"s3://mlflow-artifacts/{name}/{version}/params.json"
        }
        
        return artifacts

class KubeflowRegistry(ModelRegistryInterface):
    """Kubeflow model registry integration."""
    
    def __init__(self, kfp_endpoint: str, namespace: str = "kubeflow"):
        self.kfp_endpoint = kfp_endpoint
        self.namespace = namespace
        
    async def register_model(self, name: str, version: str, metadata: Dict[str, Any]) -> str:
        """Register model in Kubeflow registry."""
        try:
            # Simulate Kubeflow model registration
            model_id = f"kubeflow_{name}_{version}"
            
            logger.info(f"Kubeflow: Registered model {name} version {version}")
            return model_id
            
        except Exception as e:
            logger.error(f"Kubeflow registration failed: {e}")
            raise
    
    async def get_model(self, name: str, version: str) -> Dict[str, Any]:
        """Get model from Kubeflow registry."""
        model_info = {
            "name": name,
            "version": version,
            "status": "Ready",
            "model_id": f"kubeflow_{name}_{version}",
            "created_at": datetime.utcnow().isoformat(),
            "framework": "TensorFlow",
            "pipeline_id": "ml-pipeline-123"
        }
        
        return model_info
    
    async def list_models(self) -> List[Dict[str, Any]]:
        """List models from Kubeflow registry."""
        models = [
            {
                "name": "image_classification_model",
                "latest_version": "1.0.0",
                "status": "Ready",
                "pipeline_id": "ml-pipeline-123"
            }
        ]
        
        return models
    
    async def get_model_artifacts(self, name: str, version: str) -> Dict[str, str]:
        """Get model artifact paths."""
        artifacts = {
            "model_path": f"pvc://model-storage/{name}/{version}/model",
            "metadata_path": f"pvc://model-storage/{name}/{version}/metadata.json"
        }
        
        return artifacts

class SageMakerRegistry(ModelRegistryInterface):
    """AWS SageMaker model registry integration."""
    
    def __init__(self, region: str = "us-east-1"):
        self.region = region
        self.client = boto3.client("sagemaker", region_name=region)
        
    async def register_model(self, name: str, version: str, metadata: Dict[str, Any]) -> str:
        """Register model in SageMaker registry."""
        try:
            model_package_group_name = f"ModelPackageGroup-{name}"
            
            # This would use actual SageMaker CreateModel API
            model_id = f"sagemaker_{name}_{version}"
            
            logger.info(f"SageMaker: Registered model {name} version {version}")
            return model_id
            
        except ClientError as e:
            logger.error(f"SageMaker registration failed: {e}")
            raise
    
    async def get_model(self, name: str, version: str) -> Dict[str, Any]:
        """Get model from SageMaker registry."""
        try:
            # Simulate SageMaker model retrieval
            model_info = {
                "name": name,
                "version": version,
                "status": "Approved",
                "model_id": f"sagemaker_{name}_{version}",
                "created_at": datetime.utcnow().isoformat(),
                "framework": "XGBoost",
                "model_package_arn": f"arn:aws:sagemaker:{self.region}:123456789:model-package/{name}"
            }
            
            return model_info
            
        except ClientError as e:
            logger.error(f"SageMaker model retrieval failed: {e}")
            raise
    
    async def list_models(self) -> List[Dict[str, Any]]:
        """List models from SageMaker registry."""
        models = [
            {
                "name": "recommendation_model",
                "latest_version": "3.0.0",
                "status": "Approved",
                "model_package_arn": f"arn:aws:sagemaker:{self.region}:123456789:model-package/recommendation_model"
            }
        ]
        
        return models
    
    async def get_model_artifacts(self, name: str, version: str) -> Dict[str, str]:
        """Get model artifact paths."""
        artifacts = {
            "model_path": f"s3://sagemaker-{self.region}/models/{name}/{version}/model.tar.gz",
            "inference_code": f"s3://sagemaker-{self.region}/models/{name}/{version}/inference.py"
        }
        
        return artifacts

class UnifiedModelRegistry:
    """Unified interface for multiple model registries."""
    
    def __init__(self):
        self.registries: Dict[str, ModelRegistryInterface] = {}
        
    def add_registry(self, name: str, registry: ModelRegistryInterface):
        """Add a model registry."""
        self.registries[name] = registry
        logger.info(f"Added registry: {name}")
        
    async def register_model(self, registry_name: str, name: str, version: str, metadata: Dict[str, Any]) -> str:
        """Register model in specified registry."""
        registry = self.registries.get(registry_name)
        if not registry:
            raise ValueError(f"Registry {registry_name} not found")
            
        return await registry.register_model(name, version, metadata)
    
    async def get_model(self, registry_name: str, name: str, version: str) -> Dict[str, Any]:
        """Get model from specified registry."""
        registry = self.registries.get(registry_name)
        if not registry:
            raise ValueError(f"Registry {registry_name} not found")
            
        return await registry.get_model(name, version)
    
    async def list_models(self, registry_name: str) -> List[Dict[str, Any]]:
        """List models from specified registry."""
        registry = self.registries.get(registry_name)
        if not registry:
            raise ValueError(f"Registry {registry_name} not found")
            
        return await registry.list_models()
    
    async def sync_model_to_compliance(self, registry_name: str, name: str, version: str) -> Dict[str, Any]:
        """Sync model from registry to compliance platform."""
        model_info = await self.get_model(registry_name, name, version)
        
        # Convert to compliance platform format
        compliance_model = {
            "model_id": model_info["model_id"],
            "name": model_info["name"],
            "version": model_info["version"],
            "framework": model_info.get("framework", "unknown"),
            "status": model_info.get("status", "unknown"),
            "created_at": model_info.get("created_at"),
            "source_registry": registry_name,
            "compliance_status": "pending_review",
            "risk_assessment": "not_assessed"
        }
        
        logger.info(f"Synced model {name} to compliance platform")
        return compliance_model
    
    async def list_all_models(self) -> Dict[str, List[Dict[str, Any]]]:
        """List models from all registries."""
        all_models = {}
        
        for registry_name, registry in self.registries.items():
            try:
                models = await registry.list_models()
                all_models[registry_name] = models
            except Exception as e:
                logger.error(f"Failed to list models from {registry_name}: {e}")
                all_models[registry_name] = []
                
        return all_models

# Global registry instance
registry = UnifiedModelRegistry()

def init_registries():
    """Initialize all model registries."""
    # MLflow registry
    registry.add_registry("mlflow", MLflowRegistry("http://mlflow-server:5000"))
    
    # Kubeflow registry
    registry.add_registry("kubeflow", KubeflowRegistry("http://kubeflow-pipeline:3000"))
    
    # SageMaker registry
    registry.add_registry("sagemaker", SageMakerRegistry("us-east-1"))
    
    logger.info("Initialized all model registries")
    return registry

# Convenience functions
async def register_model_with_registry(
    registry_name: str,
    model_name: str,
    model_version: str,
    metadata: Dict[str, Any]
) -> str:
    """Register model with specified registry."""
    return await registry.register_model(registry_name, model_name, model_version, metadata)

async def get_models_from_registry(registry_name: str) -> List[Dict[str, Any]]:
    """Get models from specified registry."""
    return await registry.list_models(registry_name)

async def sync_all_models_to_compliance() -> Dict[str, Dict[str, Any]]:
    """Sync all models from all registries to compliance platform."""
    all_models = await registry.list_all_models()
    synced_models = {}
    
    for registry_name, models in all_models.items():
        synced_models[registry_name] = []
        for model in models:
            try:
                synced_model = await registry.sync_model_to_compliance(
                    registry_name,
                    model["name"],
                    model["latest_version"]
                )
                synced_models[registry_name].append(synced_model)
            except Exception as e:
                logger.error(f"Failed to sync model {model['name']}: {e}")
                
    return synced_models