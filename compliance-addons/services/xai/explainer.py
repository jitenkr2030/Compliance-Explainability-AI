"""
Model explainer implementations for different XAI methods.
"""
import logging
import hashlib
import pickle
from typing import Dict, Any, Optional, Tuple
import numpy as np

# XAI libraries
import shap
import lime
import lime.lime_tabular
from lime.lime_tabular import Explainer as LimeExplainer

# ML frameworks
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
import pandas as pd

logger = logging.getLogger("xai.explainer")

class ModelExplainer:
    """Unified explainer for multiple XAI methods."""
    
    def __init__(self, model_id: str, explain_method: str, config: Dict[str, Any]):
        self.model_id = model_id
        self.method = explain_method
        self.config = config
        self.model = None
        self.explainer = None
        self.feature_names = None
        
        # Load model and create explainer
        self._initialize_explainer()
    
    def _initialize_explainer(self):
        """Load model and initialize appropriate explainer."""
        try:
            # Load model (in production: from model registry/storage)
            self.model = self._load_model(self.model_id)
            
            # Get feature names (would come from model metadata)
            self.feature_names = self._get_feature_names()
            
            # Create explainer based on method
            if self.method == "shap":
                self.explainer = self._create_shap_explainer()
            elif self.method == "lime":
                self.explainer = self._create_lime_explainer()
            else:
                raise ValueError(f"Unsupported explanation method: {self.method}")
            
            logger.info(f"Initialized {self.method} explainer for model {self.model_id}")
            
        except Exception as e:
            logger.error(f"Failed to initialize explainer: {str(e)}")
            raise
    
    def _load_model(self, model_id: str):
        """Load trained model from storage."""
        # In production: load from model registry (MLflow, S3, etc.)
        # For demo: create a simple model
        
        try:
            # Try to load saved model
            model_path = f"models/{model_id}.pkl"
            with open(model_path, "rb") as f:
                return pickle.load(f)
        except FileNotFoundError:
            # Create demo model if not found
            logger.info(f"Creating demo model for {model_id}")
            return self._create_demo_model()
    
    def _create_demo_model(self):
        """Create a demo model for testing."""
        np.random.seed(42)
        n_samples = 1000
        n_features = 5
        
        # Generate synthetic data
        X = np.random.randn(n_samples, n_features)
        feature_names = [f"feature_{i}" for i in range(n_features)]
        
        # Create some correlation to make explanations meaningful
        y = (X[:, 0] + 0.5 * X[:, 1] - 0.3 * X[:, 2] + 
             np.random.randn(n_samples) * 0.1 > 0).astype(int)
        
        # Train model
        model = RandomForestClassifier(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        # Store training data for explainer
        self.training_data = X
        self.feature_names = feature_names
        
        return model
    
    def _get_feature_names(self) -> list:
        """Get feature names from model or config."""
        if self.feature_names:
            return self.feature_names
        
        # Try to get from config
        if "feature_names" in self.config:
            return self.config["feature_names"]
        
        # Generate generic names
        return [f"feature_{i}" for i in range(self.model.n_features_in_)]
    
    def _create_shap_explainer(self):
        """Create SHAP explainer based on model type."""
        model = self.model
        
        # Determine model type and create appropriate explainer
        if hasattr(model, "tree_") or hasattr(model, "estimators_"):
            # Tree-based models
            return shap.TreeExplainer(model)
        else:
            # Generic models - use KernelExplainer
            return shap.KernelExplainer(
                model.predict, 
                self.training_data if hasattr(self, 'training_data') else None
            )
    
    def _create_lime_explainer(self):
        """Create LIME explainer."""
        return LimeExplainer(
            self.training_data if hasattr(self, 'training_data') else np.random.randn(100, len(self.feature_names)),
            feature_names=self.feature_names,
            class_names=["negative", "positive"] if hasattr(self.model, "classes_") else ["output"],
            mode="classification" if hasattr(self.model, "predict_proba") else "regression"
        )
    
    async def explain(self, input_features: Dict[str, Any], tenant_id: str) -> Dict[str, Any]:
        """Generate explanation for input features."""
        try:
            # Convert input to model format
            features_array = self._features_to_array(input_features)
            
            # Generate explanation
            if self.method == "shap":
                return await self._explain_shap(features_array)
            elif self.method == "lime":
                return await self._explain_lime(features_array)
            else:
                raise ValueError(f"Method {self.method} not implemented")
                
        except Exception as e:
            logger.error(f"Error generating explanation: {str(e)}")
            raise
    
    def _features_to_array(self, input_features: Dict[str, Any]) -> np.ndarray:
        """Convert input features dict to numpy array."""
        try:
            # Ensure order matches training data
            features = []
            for name in self.feature_names:
                if name not in input_features:
                    logger.warning(f"Missing feature {name}, using 0")
                    features.append(0.0)
                else:
                    features.append(float(input_features[name]))
            
            return np.array(features).reshape(1, -1)
            
        except Exception as e:
            logger.error(f"Error converting features to array: {str(e)}")
            raise
    
    async def _explain_shap(self, features_array: np.ndarray) -> Dict[str, Any]:
        """Generate SHAP explanation."""
        try:
            # Get SHAP values
            shap_values = self.explainer.shap_values(features_array)
            
            # Handle multi-class case
            if isinstance(shap_values, list):
                # Classification with multiple classes
                shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]
            
            # Convert to feature contributions
            contributions = {
                name: float(shap_values[0][i])
                for i, name in enumerate(self.feature_names)
            }
            
            # Generate text explanation
            text_explanation = self._generate_text_explanation(
                input_features=dict(zip(self.feature_names, features_array[0])),
                contributions=contributions
            )
            
            # Get prediction
            try:
                prediction = self.model.predict_proba(features_array)
                predicted_class = np.argmax(prediction[0])
                confidence = float(prediction[0][predicted_class])
            except:
                prediction = self.model.predict(features_array)
                predicted_class = float(prediction[0])
                confidence = 1.0
            
            return {
                "method": "shap",
                "contributions": contributions,
                "text_explanation": text_explanation,
                "prediction": {
                    "class": predicted_class,
                    "confidence": confidence
                },
                "visualization_data": {
                    "feature_names": self.feature_names,
                    "contributions": list(contributions.values()),
                    "baseline": float(self.explainer.expected_value) if hasattr(self.explainer, "expected_value") else 0.0
                }
            }
            
        except Exception as e:
            logger.error(f"Error in SHAP explanation: {str(e)}")
            raise
    
    async def _explain_lime(self, features_array: np.ndarray) -> Dict[str, Any]:
        """Generate LIME explanation."""
        try:
            # Get LIME explanation
            lime_exp = self.explainer.explain_instance(
                features_array[0],
                self.model.predict,
                num_features=len(self.feature_names)
            )
            
            # Extract feature importance
            feature_importance = {}
            for feature, importance in lime_exp.as_list():
                feature_importance[feature] = float(importance)
            
            # Generate text explanation
            text_explanation = self._generate_text_explanation(
                input_features=dict(zip(self.feature_names, features_array[0])),
                contributions=feature_importance
            )
            
            # Get prediction
            try:
                prediction = self.model.predict_proba(features_array)
                predicted_class = np.argmax(prediction[0])
                confidence = float(prediction[0][predicted_class])
            except:
                prediction = self.model.predict(features_array)
                predicted_class = float(prediction[0])
                confidence = 1.0
            
            return {
                "method": "lime",
                "contributions": feature_importance,
                "text_explanation": text_explanation,
                "prediction": {
                    "class": predicted_class,
                    "confidence": confidence
                },
                "visualization_data": {
                    "feature_names": list(feature_importance.keys()),
                    "contributions": list(feature_importance.values()),
                    "model_weights": lime_exp.local_exp
                }
            }
            
        except Exception as e:
            logger.error(f"Error in LIME explanation: {str(e)}")
            raise
    
    def _generate_text_explanation(self, 
                                 input_features: Dict[str, float],
                                 contributions: Dict[str, float]) -> str:
        """Generate human-readable text explanation."""
        try:
            # Sort contributions by absolute value
            sorted_contribs = sorted(
                contributions.items(), 
                key=lambda x: abs(x[1]), 
                reverse=True
            )
            
            # Generate explanation
            explanation_parts = []
            
            if sorted_contribs:
                top_positive = [(name, contrib) for name, contrib in sorted_contribs if contrib > 0][:3]
                top_negative = [(name, contrib) for name, contrib in sorted_contribs if contrib < 0][-3:]
                
                if top_positive:
                    features = ", ".join([f"{name} ({contrib:.3f})" for name, contrib in top_positive])
                    explanation_parts.append(f"Features increasing prediction: {features}")
                
                if top_negative:
                    features = ", ".join([f"{name} ({contrib:.3f})" for name, contrib in top_negative])
                    explanation_parts.append(f"Features decreasing prediction: {features}")
            
            if not explanation_parts:
                explanation_parts.append("No significant feature contributions found.")
            
            return ". ".join(explanation_parts)
            
        except Exception as e:
            logger.error(f"Error generating text explanation: {str(e)}")
            return "Explanation generated but text summary unavailable."

class CachedExplainer:
    """Cache for explainers to improve performance."""
    
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.cache = {}
        self.access_count = {}
    
    def get(self, key: str) -> Optional[ModelExplainer]:
        """Get explainer from cache."""
        if key in self.cache:
            self.access_count[key] = self.access_count.get(key, 0) + 1
            return self.cache[key]
        return None
    
    def put(self, key: str, explainer: ModelExplainer):
        """Put explainer in cache."""
        if len(self.cache) >= self.max_size:
            # Remove least recently used
            lru_key = min(self.access_count, key=self.access_count.get)
            del self.cache[lru_key]
            del self.access_count[lru_key]
        
        self.cache[key] = explainer
        self.access_count[key] = 1

# Global cache
explainer_cache = CachedExplainer()