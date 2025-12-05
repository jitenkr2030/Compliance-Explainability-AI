# 🚀 Compliance & Explainability Add-ons Platform

Enterprise-grade AI compliance and explainability platform for regulated industries. Provides explainable AI, bias detection, risk monitoring, and compliance reporting as microservices.

## 🎯 Features

### ✅ **Explainable AI (XAI) Service**
- **SHAP, LIME, Integrated Gradients** explanations
- **Per-prediction explanations** with low latency
- **Batch processing** for multiple predictions
- **Multiple ML frameworks** support (sklearn, PyTorch, TensorFlow)
- **Text explanations** and visualization data

### 🔍 **Bias Detection Engine**
- **AIF360 & Fairlearn** integration
- **Demographic parity, Equal opportunity** metrics
- **Disparate impact** analysis
- **Real-time monitoring** and alerts
- **Continuous bias scanning**

### ⚠️ **Risk & Health Scanner**
- **Data drift detection** (population, feature, label drift)
- **Concept drift** analysis
- **Model performance** monitoring
- **Security threats** detection
- **Anomaly detection** in input data

### 📊 **Compliance Dashboard**
- **Real-time monitoring** web interface
- **Interactive charts** with Plotly.js
- **Compliance scoring** and metrics
- **Alert management** system
- **Regulatory report** generation

### 🔐 **Audit Logging System**
- **Immutable, signed** audit trails
- **Cryptographic integrity** verification
- **Chain of custody** tracking
- **Comprehensive search** and filtering
- **Export capabilities** (JSON, CSV)

### 🛡️ **Differential Privacy Accounting**
- **Epsilon budget tracking** per model
- **Privacy proof generation**
- **Multiple privacy mechanisms** (Gaussian, Laplace)
- **Privacy audit trails**
- **Regulatory compliance** reports

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   API Gateway   │    │  Load Balancer  │    │  Kubernetes     │
│   (Gateway)     │    │     (NGINX)     │    │   (K8s)         │
└─────────┬───────┘    └─────────┬───────┘    └─────────┬───────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
    ┌────────────────────────────┼────────────────────────────┐
    │                   Microservices Layer                  │
    ├──────────────┬──────────────┬──────────────┬───────────┤
    │ XAI Service  │ Bias Service │ Risk Service │ Dashboard │
    │   :8001      │    :8002     │    :8003     │   :8004   │
    ├──────────────┼──────────────┼──────────────┼───────────┤
    │DP Accounting │ Audit Log    │   SDK/Lib    │ Monitoring│
    │   :8005      │    :8006     │   (Python)   │ (Prometheus│
    └──────────────┴──────────────┴──────────────┴───────────┘
                                 │
    ┌────────────────────────────┼────────────────────────────┐
    │                 Data Layer                       │
    ├─────────────────┬─────────────────┬─────────────────┤
    │  PostgreSQL     │    S3 Storage   │   Redis Cache   │
    │ (Metadata)      │ (Models/Reports)│   (Sessions)    │
    └─────────────────┴─────────────────┴─────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Docker & Docker Compose
- Kubernetes (optional, for production)
- PostgreSQL 14+
- Redis 6+

### Local Development Setup

1. **Clone the repository**
```bash
git clone <repository-url>
cd compliance-addons
```

2. **Install Python dependencies**
```bash
pip install -r requirements.txt
```

3. **Setup environment variables**
```bash
cp .env.example .env
# Edit .env with your configuration
```

4. **Start services locally**
```bash
# Start all services
./scripts/start-local.sh

# Or start individually
python services/xai/main.py        # XAI Service on :8001
python services/bias/main.py       # Bias Service on :8002
python services/risk/main.py       # Risk Service on :8003
python services/dashboard/main.py  # Dashboard on :8004
```

5. **Access the dashboard**
Open your browser to `http://localhost:8004/dashboard`

### Docker Deployment

```bash
# Build all images
docker-compose build

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Kubernetes Deployment

```bash
# Apply all deployments
kubectl apply -f infra/k8s/

# Check status
kubectl get pods -n compliance-platform

# Access dashboard (LoadBalancer IP)
kubectl get svc dashboard-service -n compliance-platform
```

## 📚 API Documentation

### XAI Service API

```python
# Generate explanation
POST /v1/explain
{
    "model_id": "model-001",
    "input_features": {"age": 25, "income": 50000},
    "explain_method": "shap"
}

# Batch explanations
POST /v1/explain/batch
{
    "model_id": "model-001", 
    "input_features_list": [{"age": 25}, {"age": 35}],
    "explain_method": "shap"
}
```

### Bias Detection API

```python
# Run bias scan
POST /v1/bias/scan
{
    "model_id": "model-001",
    "protected_attribute": "age",
    "dataset_data": [...],
    "threshold": 0.8
}

# Start monitoring
POST /v1/bias/monitoring/start
```

### Risk Monitoring API

```python
# Run risk scan
POST /v1/risk/scan
{
    "model_id": "model-001",
    "scan_type": "data_drift",
    "current_data": [...],
    "thresholds": {"drift_threshold": 0.3}
}
```

### Python SDK Usage

```python
from compliance_sdk import ComplianceClient

# Initialize client
client = ComplianceClient(
    base_url="https://api.compliance-platform.com",
    api_key="your-api-key",
    tenant_id="your-tenant"
)

# Generate explanation
explanation = client.explain(
    model_id="model-001",
    input_features={"age": 25, "income": 50000}
)

# Run bias scan
bias_report = client.run_bias_scan(
    model_id="model-001",
    protected_attribute="age",
    dataset=your_dataset
)

# Track differential privacy
dp_result = client.track_dp_operation(
    model_id="model-001",
    operation_type="training",
    epsilon=1.0,
    sensitivity=1.0
)
```

## 🔧 Configuration

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/compliance_db

# Authentication
JWT_SECRET=your-jwt-secret
PUBLIC_KEY_PEM=-----BEGIN PUBLIC KEY-----\n...

# Services
REDIS_URL=redis://localhost:6379/0
AUDIT_LOG_DIR=/var/lib/compliance/audit

# Compliance Settings
DEFAULT_EPSILON_BUDGET=10.0
DEFAULT_BIAS_THRESHOLD=0.8
DEFAULT_RISK_THRESHOLD=0.5

# Monitoring
PROMETHEUS_PORT=9090
GRAFANA_PORT=3000
```

### Database Schema

The platform uses PostgreSQL with the following main tables:

- `models` - AI model registry
- `explanations` - Generated explanations
- `bias_scans` - Bias detection results
- `risk_scans` - Risk assessment results
- `audit_logs` - Immutable audit trail
- `differential_privacy` - Privacy budget tracking

## 🛡️ Security Features

### Multi-Tenant Architecture
- **Tenant isolation** at database and API level
- **Role-based access control** (RBAC)
- **API key authentication** with JWT tokens
- **Tenant-specific encryption** keys

### Audit & Compliance
- **Immutable audit logs** with cryptographic signatures
- **Chain of custody** verification
- **Compliance scoring** per model
- **Regulatory export** capabilities (GDPR, RBI, SEBI, FDA)

### Data Protection
- **Encrypted data at rest** and in transit
- **Differential privacy** mechanisms
- **Data minimization** principles
- **Right to be forgotten** implementation

## 📈 Monitoring & Observability

### Metrics Collection
- **Prometheus** integration for metrics
- **Grafana** dashboards for visualization
- **ELK Stack** for log aggregation
- **Custom business metrics** per service

### Health Checks
- **Service health** endpoints
- **Database connectivity** checks
- **External dependency** monitoring
- **Performance benchmarking**

### Alerting
- **Slack/Teams** integration
- **Email notifications** for critical issues
- **PagerDuty** support for on-call
- **Custom alert rules** configuration

## 🎯 Compliance Frameworks

### Supported Regulations
- **GDPR** (General Data Protection Regulation)
- **CCPA** (California Consumer Privacy Act)
- **RBI** (Reserve Bank of India - Banking)
- **SEBI** (Securities and Exchange Board of India)
- **FDA** (Food and Drug Administration)
- **Basel III** (Banking - Risk Management)

### Compliance Features
- **Automated report generation** for each regulation
- **Compliance scoring** and trending
- **Violation detection** and alerting
- **Audit trail** verification
- **Data processing** documentation

## 💰 Pricing & Commercialization

### SaaS Pricing Tiers

**Basic Plan - $500/month**
- Up to 10 models
- SHAP explanations
- Basic bias detection
- Standard support

**Professional Plan - $2,000/month**
- Up to 50 models
- Advanced bias detection
- Risk monitoring
- Compliance reports
- Priority support

**Enterprise Plan - $5,000+/month**
- Unlimited models
- White-label deployment
- Custom integrations
- 24/7 support
- SLA guarantees

### Revenue Sharing Model
- **5-10% revenue share** for compliance cost savings
- **Partner program** for consulting services
- **Co-managed** compliance programs

## 🧪 Testing

### Unit Tests
```bash
# Run all tests
pytest tests/ --cov=services

# Run specific service tests
pytest tests/services/xai/ -v
```

### Integration Tests
```bash
# Run integration test suite
pytest tests/integration/ -v

# Load testing
locust -f tests/load/test_api.py
```

### Compliance Testing
```bash
# Test bias detection accuracy
python tests/compliance/test_bias_accuracy.py

# Test audit log integrity
python tests/compliance/test_audit_integrity.py
```

## 🚀 Production Deployment

### High Availability Setup
- **Multi-region deployment** for disaster recovery
- **Database clustering** with automatic failover
- **Load balancing** with health checks
- **Horizontal scaling** for microservices

### Security Hardening
- **TLS encryption** for all communications
- **API rate limiting** and DDoS protection
- **Vulnerability scanning** and patching
- **Security audit** and penetration testing

### Performance Optimization
- **Redis caching** for frequently accessed data
- **Database indexing** for fast queries
- **Connection pooling** for database efficiency
- **Async processing** for heavy computations

## 📞 Support & Documentation

### Technical Support
- **Documentation**: [docs.compliance-platform.com](https://docs.compliance-platform.com)
- **API Reference**: [api.compliance-platform.com/docs](https://api.compliance-platform.com/docs)
- **Community Forum**: [community.compliance-platform.com](https://community.compliance-platform.com)

### Enterprise Support
- **Dedicated support** team
- **Custom integrations** assistance
- **Training and onboarding** services
- **Consultation** for compliance requirements

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

### Development Setup
```bash
# Fork and clone the repository
git clone https://github.com/yourusername/compliance-addons.git
cd compliance-addons

# Install development dependencies
pip install -r requirements-dev.txt

# Run development server
./scripts/dev-setup.sh

# Run tests before committing
pytest && black . && isort . && flake8
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🏆 Acknowledgments

- **IBM AIF360** for bias detection algorithms
- **SHAP** library for explainable AI
- **FastAPI** for high-performance API framework
- **Kubernetes** for container orchestration
- **Plotly** for interactive visualizations

---

**Built with ❤️ by MiniMax Agent**

*Enterprise-grade AI compliance and explainability platform for regulated industries.*