"""
Compliance Platform Python SDK
Easy integration for customers to use compliance and explainability services.
"""
import requests
import json
import time
import logging
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import hashlib

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("compliance_sdk")

class ComplianceClient:
    """
    Main client for the Compliance & Explainability Platform.
    
    Example usage:
        client = ComplianceClient(
            base_url="https://api.compliance-platform.com",
            api_key="your-api-key"
        )
        
        # Generate explanation
        explanation = client.explain(
            model_id="model-001",
            input_features={"age": 25, "income": 50000}
        )
        
        # Run bias scan
        bias_report = client.run_bias_scan(
            model_id="model-001",
            protected_attribute="age"
        )
    """
    
    def __init__(self, base_url: str, api_key: str, tenant_id: Optional[str] = None):
        """
        Initialize the compliance client.
        
        Args:
            base_url: Base URL of the compliance platform API
            api_key: API key for authentication
            tenant_id: Optional tenant ID for multi-tenant setups
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.tenant_id = tenant_id
        
        # Create session with headers
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ComplianceSDK/1.0.0"
        })
        
        if tenant_id:
            self.session.headers["X-Tenant-ID"] = tenant_id
        
        logger.info(f"ComplianceClient initialized with base_url: {base_url}")
    
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None, 
                     params: Optional[Dict] = None) -> Dict[str, Any]:
        """Make HTTP request to the compliance platform."""
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = self.session.request(
                method=method,
                url=url,
                json=data,
                params=params
            )
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            error_detail = "Unknown error"
            try:
                error_detail = e.response.json().get("detail", "Unknown error")
            except:
                error_detail = f"HTTP {e.response.status_code}: {e.response.reason}"
            
            logger.error(f"API request failed: {error_detail}")
            raise Exception(f"API request failed: {error_detail}")
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {str(e)}")
            raise Exception(f"Request failed: {str(e)}")
    
    # Explainable AI Methods
    
    def explain(self, model_id: str, input_features: Dict[str, Any], 
               method: str = "shap", **kwargs) -> Dict[str, Any]:
        """
        Generate explanation for a single prediction.
        
        Args:
            model_id: ID of the model to explain
            input_features: Dictionary of input features
            method: Explanation method ("shap", "lime", "integrated_gradients")
            **kwargs: Additional parameters for the explainer
            
        Returns:
            Dictionary containing explanation results
        """
        logger.info(f"Generating explanation for model {model_id}")
        
        request_data = {
            "model_id": model_id,
            "input_features": input_features,
            "explain_method": method
        }
        
        if kwargs:
            request_data["explainer_config"] = kwargs
        
        return self._make_request("POST", "/v1/explain", data=request_data)
    
    def explain_batch(self, model_id: str, input_features_list: List[Dict[str, Any]], 
                     method: str = "shap", **kwargs) -> Dict[str, Any]:
        """
        Generate explanations for multiple predictions.
        
        Args:
            model_id: ID of the model to explain
            input_features_list: List of input feature dictionaries
            method: Explanation method ("shap", "lime", "integrated_gradients")
            **kwargs: Additional parameters for the explainer
            
        Returns:
            Dictionary with batch ID and status
        """
        logger.info(f"Starting batch explanation for {len(input_features_list)} inputs")
        
        request_data = {
            "model_id": model_id,
            "input_features_list": input_features_list,
            "explain_method": method
        }
        
        if kwargs:
            request_data["explainer_config"] = kwargs
        
        return self._make_request("POST", "/v1/explain/batch", data=request_data)
    
    def get_batch_status(self, batch_id: str) -> Dict[str, Any]:
        """Get status of batch explanation."""
        return self._make_request("GET", f"/v1/explain/batch/{batch_id}/status")
    
    # Bias Detection Methods
    
    def run_bias_scan(self, model_id: str, protected_attribute: str, dataset: Union[str, List[Dict]], 
                     threshold: float = 0.8, scan_type: str = "batch", **kwargs) -> Dict[str, Any]:
        """
        Run bias detection scan on a model.
        
        Args:
            model_id: ID of the model to scan
            protected_attribute: Name of the protected attribute to analyze
            dataset: Dataset path, URL, or list of dictionaries
            threshold: Bias threshold for alerts
            scan_type: Type of scan ("batch", "real_time", "scheduled")
            **kwargs: Additional scan parameters
            
        Returns:
            Dictionary containing scan results
        """
        logger.info(f"Running bias scan for model {model_id}, attribute: {protected_attribute}")
        
        request_data = {
            "model_id": model_id,
            "protected_attribute": protected_attribute,
            "dataset_name": "user_dataset",
            "threshold": threshold,
            "scan_type": scan_type
        }
        
        # Handle dataset
        if isinstance(dataset, str):
            request_data["dataset_path"] = dataset
        elif isinstance(dataset, list):
            request_data["dataset_data"] = dataset
        else:
            raise ValueError("Dataset must be path (string) or data (list)")
        
        if kwargs:
            request_data.update(kwargs)
        
        return self._make_request("POST", "/v1/bias/scan", data=request_data)
    
    def get_bias_scan_results(self, scan_id: str) -> Dict[str, Any]:
        """Get bias scan results."""
        return self._make_request("GET", f"/v1/bias/scan/{scan_id}/results")
    
    def get_bias_metrics(self) -> Dict[str, Any]:
        """Get bias detection metrics."""
        return self._make_request("GET", "/v1/bias/metrics")
    
    def start_bias_monitoring(self) -> Dict[str, Any]:
        """Start continuous bias monitoring."""
        return self._make_request("POST", "/v1/bias/monitoring/start")
    
    def stop_bias_monitoring(self) -> Dict[str, Any]:
        """Stop continuous bias monitoring."""
        return self._make_request("POST", "/v1/bias/monitoring/stop")
    
    # Risk and Drift Detection Methods
    
    def run_risk_scan(self, model_id: str, scan_type: str, **kwargs) -> Dict[str, Any]:
        """
        Run risk scan on a model.
        
        Args:
            model_id: ID of the model to scan
            scan_type: Type of scan ("data_drift", "concept_drift", "performance", "security")
            **kwargs: Additional scan parameters
            
        Returns:
            Dictionary containing scan results
        """
        logger.info(f"Running {scan_type} risk scan for model {model_id}")
        
        request_data = {
            "model_id": model_id,
            "scan_type": scan_type
        }
        
        if kwargs:
            request_data.update(kwargs)
        
        return self._make_request("POST", "/v1/risk/scan", data=request_data)
    
    def get_risk_scan_results(self, scan_id: str) -> Dict[str, Any]:
        """Get risk scan results."""
        return self._make_request("GET", f"/v1/risk/scan/{scan_id}/results")
    
    def get_risk_metrics(self) -> Dict[str, Any]:
        """Get risk monitoring metrics."""
        return self._make_request("GET", "/v1/risk/metrics")
    
    # Differential Privacy Methods
    
    def track_dp_operation(self, model_id: str, operation_type: str, epsilon: float, 
                          sensitivity: float, delta: float = 1e-5, 
                          mechanism: str = "gaussian", **kwargs) -> Dict[str, Any]:
        """
        Track differential privacy operation.
        
        Args:
            model_id: ID of the model
            operation_type: Type of operation ("training", "inference", "query")
            epsilon: Privacy parameter
            sensitivity: Sensitivity of the operation
            delta: Privacy parameter (default: 1e-5)
            mechanism: Privacy mechanism ("gaussian", "laplace", "exponential")
            **kwargs: Additional metadata
            
        Returns:
            Dictionary with tracking results
        """
        logger.info(f"Tracking DP operation: {operation_type} with epsilon {epsilon}")
        
        request_data = {
            "model_id": model_id,
            "operation_type": operation_type,
            "epsilon": epsilon,
            "delta": delta,
            "sensitivity": sensitivity,
            "mechanism": mechanism
        }
        
        if kwargs:
            request_data["additional_metadata"] = kwargs
        
        response = self._make_request("POST", "/v1/dp/track", data=request_data)
        return response["result"]
    
    def get_privacy_budget(self, model_id: str) -> Dict[str, Any]:
        """Get current privacy budget for model."""
        return self._make_request("GET", f"/v1/dp/budget/{model_id}")
    
    def generate_privacy_proof(self, model_id: str, proof_type: str = "comprehensive") -> Dict[str, Any]:
        """Generate privacy proof for model."""
        return self._make_request(
            "POST", 
            f"/v1/dp/proof/generate?model_id={model_id}&proof_type={proof_type}"
        )
    
    def verify_privacy_proof(self, proof_id: str, verification_code: str) -> Dict[str, Any]:
        """Verify privacy proof authenticity."""
        return self._make_request("GET", f"/v1/dp/proof/{proof_id}/verify?verification_code={verification_code}")
    
    def get_dp_history(self, model_id: str, limit: int = 100) -> Dict[str, Any]:
        """Get DP operations history."""
        return self._make_request("GET", f"/v1/dp/history/{model_id}?limit={limit}")
    
    # Audit Log Methods
    
    def log_audit_event(self, action: str, model_id: str, **kwargs) -> Dict[str, Any]:
        """
        Log audit event.
        
        Args:
            action: Type of action
            model_id: ID of the model
            **kwargs: Additional event data
            
        Returns:
            Dictionary with log result
        """
        logger.info(f"Logging audit event: {action}")
        
        request_data = {
            "tenant_id": self.tenant_id or "default",
            "action": action,
            "model_id": model_id,
            "correlator": f"client-{int(time.time() * 1000000)}",
            "metadata": kwargs
        }
        
        return self._make_request("POST", "/v1/audit/entry", data=request_data)
    
    def verify_audit_chain(self) -> Dict[str, Any]:
        """Verify audit log chain integrity."""
        return self._make_request("POST", "/v1/audit/verify")
    
    def query_audit_logs(self, **filters) -> Dict[str, Any]:
        """Query audit logs with filters."""
        return self._make_request("POST", "/v1/audit/query", data=filters)
    
    def get_audit_statistics(self) -> Dict[str, Any]:
        """Get audit log statistics."""
        return self._make_request("GET", "/v1/audit/stats")
    
    # Compliance Reporting Methods
    
    def generate_compliance_report(self, report_type: str, start_date: datetime, 
                                 end_date: datetime, **options) -> Dict[str, Any]:
        """
        Generate compliance report.
        
        Args:
            report_type: Type of report ("rbi", "sebi", "gdpr", "hipaa", "comprehensive")
            start_date: Start date for report period
            end_date: End date for report period
            **options: Additional report options
            
        Returns:
            Dictionary with report generation status
        """
        logger.info(f"Generating {report_type} compliance report")
        
        request_data = {
            "report_type": report_type,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            **options
        }
        
        return self._make_request("POST", "/api/reports/generate", data=request_data)
    
    def get_report_status(self, report_id: str) -> Dict[str, Any]:
        """Get compliance report status."""
        return self._make_request("GET", f"/api/reports/{report_id}")
    
    def download_report(self, report_id: str) -> Dict[str, Any]:
        """Download compliance report."""
        return self._make_request("GET", f"/api/reports/{report_id}/download")
    
    # Dashboard Methods
    
    def get_dashboard_summary(self) -> Dict[str, Any]:
        """Get dashboard summary data."""
        return self._make_request("GET", "/api/dashboard/summary")
    
    def get_models_data(self) -> Dict[str, Any]:
        """Get models data for dashboard."""
        return self._make_request("GET", "/api/dashboard/models")
    
    def get_bias_trends(self) -> Dict[str, Any]:
        """Get bias trends data."""
        return self._make_request("GET", "/api/dashboard/bias-trends")
    
    def get_risk_trends(self) -> Dict[str, Any]:
        """Get risk trends data."""
        return self._make_request("GET", "/api/dashboard/risk-trends")
    
    def get_recent_alerts(self) -> Dict[str, Any]:
        """Get recent alerts."""
        return self._make_request("GET", "/api/dashboard/alerts")
    
    # Utility Methods
    
    def health_check(self) -> Dict[str, Any]:
        """Check service health."""
        return self._make_request("GET", "/health")
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get system health status."""
        return self._make_request("GET", "/api/admin/health")

# Convenience functions for common operations

def create_explanation_client(base_url: str, api_key: str, tenant_id: str = None) -> ComplianceClient:
    """Create a client specifically for XAI operations."""
    return ComplianceClient(base_url, api_key, tenant_id)

def create_bias_client(base_url: str, api_key: str, tenant_id: str = None) -> ComplianceClient:
    """Create a client specifically for bias detection."""
    return ComplianceClient(base_url, api_key, tenant_id)

def create_risk_client(base_url: str, api_key: str, tenant_id: str = None) -> ComplianceClient:
    """Create a client specifically for risk monitoring."""
    return ComplianceClient(base_url, api_key, tenant_id)

# Easy integration helpers

class ModelWrapper:
    """Wrapper class for easy model integration with compliance features."""
    
    def __init__(self, model, compliance_client: ComplianceClient, model_id: str):
        """
        Wrap a model with compliance features.
        
        Args:
            model: The original model
            compliance_client: Compliance client instance
            model_id: ID of the model in the compliance system
        """
        self.model = model
        self.client = compliance_client
        self.model_id = model_id
    
    def predict(self, X, explain: bool = False, return_explanation: bool = False, **kwargs):
        """
        Make prediction with optional explanation.
        
        Args:
            X: Input features
            explain: Whether to generate explanation
            return_explanation: Whether to return explanation with prediction
            **kwargs: Additional explanation parameters
            
        Returns:
            Prediction(s) and optionally explanation(s)
        """
        # Make original prediction
        predictions = self.model.predict(X)
        
        if not explain and not return_explanation:
            return predictions
        
        explanations = []
        
        # Generate explanations for each prediction
        if hasattr(X, 'iloc'):  # DataFrame
            for idx in X.index:
                features = X.loc[idx].to_dict()
                explanation = self.client.explain(
                    model_id=self.model_id,
                    input_features=features,
                    **kwargs
                )
                explanations.append(explanation)
        else:  # Array or list
            for features in X:
                if isinstance(features, dict):
                    explanation = self.client.explain(
                        model_id=self.model_id,
                        input_features=features,
                        **kwargs
                    )
                else:
                    # Assume array-like, convert to dict with generic names
                    feature_dict = {f"feature_{i}": float(val) for i, val in enumerate(features)}
                    explanation = self.client.explain(
                        model_id=self.model_id,
                        input_features=feature_dict,
                        **kwargs
                    )
                explanations.append(explanation)
        
        if return_explanation:
            return predictions, explanations
        else:
            return predictions
    
    def predict_proba(self, X, explain: bool = False, return_explanation: bool = False, **kwargs):
        """Predict probabilities with optional explanation."""
        # Make original prediction
        probabilities = self.model.predict_proba(X)
        
        if not explain and not return_explanation:
            return probabilities
        
        # Generate explanations using the probabilities
        explanations = []
        predictions = self.model.predict(X)
        
        if hasattr(X, 'iloc'):  # DataFrame
            for idx in X.index:
                features = X.loc[idx].to_dict()
                explanation = self.client.explain(
                    model_id=self.model_id,
                    input_features=features,
                    **kwargs
                )
                explanations.append(explanation)
        else:  # Array
            for features in X:
                if isinstance(features, dict):
                    explanation = self.client.explain(
                        model_id=self.model_id,
                        input_features=features,
                        **kwargs
                    )
                else:
                    feature_dict = {f"feature_{i}": float(val) for i, val in enumerate(features)}
                    explanation = self.client.explain(
                        model_id=self.model_id,
                        input_features=feature_dict,
                        **kwargs
                    )
                explanations.append(explanation)
        
        if return_explanation:
            return probabilities, explanations
        else:
            return probabilities

# Example usage script
if __name__ == "__main__":
    # Example usage
    client = ComplianceClient(
        base_url="http://localhost:8000",
        api_key="demo-api-key",
        tenant_id="demo-tenant"
    )
    
    # Check health
    try:
        health = client.health_check()
        print(f"Health check: {health}")
    except Exception as e:
        print(f"Health check failed: {e}")
    
    # Example model wrapper usage
    from sklearn.ensemble import RandomForestClassifier
    import numpy as np
    
    # Create sample model
    model = RandomForestClassifier(n_estimators=10, random_state=42)
    X_train = np.random.randn(100, 5)
    y_train = np.random.randint(0, 2, 100)
    model.fit(X_train, y_train)
    
    # Wrap with compliance features
    wrapped_model = ModelWrapper(model, client, "demo-model-001")
    
    # Make prediction with explanation
    X_test = np.random.randn(5, 5)
    predictions, explanations = wrapped_model.predict(X_test, explain=True, return_explanation=True)
    
    print(f"Predictions: {predictions}")
    print(f"First explanation: {explanations[0]}")