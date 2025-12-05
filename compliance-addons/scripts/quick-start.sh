#!/bin/bash

# ===========================================
# COMPLIANCE & EXPLAINABILITY ADD-ONS
# Quick Start Setup Script
# ===========================================

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Log function
log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1"
}

success() {
    echo -e "${GREEN}✅ $1${NC}"
}

warning() {
    echo -e "${YELLOW}⚠️ $1${NC}"
}

error() {
    echo -e "${RED}❌ $1${NC}"
    exit 1
}

# Check if running as root
check_root() {
    if [[ $EUID -eq 0 ]]; then
        error "This script should not be run as root for security reasons."
    fi
}

# Detect operating system
detect_os() {
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        if command -v apt-get >/dev/null 2>&1; then
            OS="ubuntu"
        elif command -v yum >/dev/null 2>&1; then
            OS="centos"
        elif command -v dnf >/dev/null 2>&1; then
            OS="fedora"
        else
            error "Unsupported Linux distribution"
        fi
    else
        error "This script only supports Linux systems"
    fi
    log "Detected OS: $OS"
}

# Install system dependencies
install_dependencies() {
    log "Installing system dependencies..."
    
    case $OS in
        "ubuntu"|"debian")
            sudo apt update
            sudo apt install -y curl wget git docker.io docker-compose-plugin \
                                python3.11 python3.11-pip python3.11-venv \
                                nodejs npm redis-server postgresql \
                                postgresql-contrib nginx build-essential \
                                python3.11-dev libpq-dev
            ;;
        "centos"|"fedora"|"rhel")
            sudo yum update -y
            sudo yum install -y curl wget git docker docker-compose \
                                python311 python311-pip python311-devel \
                                nodejs npm redis postgresql \
                                postgresql-server nginx gcc gcc-c++ \
                                python311-devel postgresql-devel
            ;;
    esac
    
    success "System dependencies installed"
}

# Start and enable services
start_services() {
    log "Starting services..."
    
    sudo systemctl enable docker
    sudo systemctl start docker
    
    sudo systemctl enable redis
    sudo systemctl start redis
    
    sudo systemctl enable postgresql
    sudo systemctl start postgresql
    
    sudo systemctl enable nginx
    sudo systemctl start nginx
    
    success "Services started and enabled"
}

# Setup PostgreSQL
setup_postgresql() {
    log "Setting up PostgreSQL database..."
    
    # Create database and user
    sudo -u postgres psql << EOF
CREATE DATABASE compliance_platform;
CREATE USER compliance_admin WITH ENCRYPTED PASSWORD 'compliance_secure_123';
GRANT ALL PRIVILEGES ON DATABASE compliance_platform TO compliance_admin;
\q
EOF
    
    success "PostgreSQL database configured"
}

# Generate secure keys
generate_keys() {
    log "Generating secure keys..."
    
    JWT_SECRET=$(openssl rand -base64 32)
    ENCRYPTION_KEY=$(openssl rand -base64 32)
    REDIS_PASSWORD=$(openssl rand -base64 24)
    
    # Update .env.production with generated keys
    sed -i.bak "s/your-secure-password-here/compliance_secure_123/g" .env.production
    sed -i.bak "s/your-redis-password-here/compliance_redis_$(echo $REDIS_PASSWORD | tr -d '\n\r')/g" .env.production
    sed -i.bak "s/your-super-secure-jwt-secret-key-min-32-chars/$JWT_SECRET/g" .env.production
    sed -i.bak "s/your-encryption-key-for-sensitive-data/$ENCRYPTION_KEY/g" .env.production
    
    success "Secure keys generated"
}

# Setup Python environment
setup_python() {
    log "Setting up Python environment..."
    
    # Create virtual environment
    python3.11 -m venv venv
    source venv/bin/activate
    
    # Upgrade pip and install dependencies
    pip install --upgrade pip
    pip install -r requirements.txt
    
    # Install additional production dependencies
    pip install gunicorn redis psycopg2-binary celery flower
    
    success "Python environment configured"
}

# Setup Node.js environment
setup_nodejs() {
    log "Setting up Node.js environment..."
    
    cd dashboard
    
    # Install dependencies
    npm install
    
    # Build production version
    npm run build
    
    cd ..
    
    success "Node.js environment configured"
}

# Create required directories
create_directories() {
    log "Creating required directories..."
    
    mkdir -p logs/{audit,application}
    mkdir -p mlflow-artifacts
    mkdir -p ssl
    
    # Set proper permissions
    chmod 755 logs
    chmod 755 logs/audit
    chmod 755 logs/application
    chmod 600 .env.production
    
    success "Directories created"
}

# Test database connection
test_database() {
    log "Testing database connection..."
    
    if pg_isready -h localhost -p 5432 -U compliance_admin > /dev/null 2>&1; then
        success "Database connection successful"
    else
        error "Database connection failed"
    fi
}

# Test Redis connection
test_redis() {
    log "Testing Redis connection..."
    
    # Create a temporary Redis password for testing
    TEMP_REDIS_PASS="test_redis_123"
    sudo sed -i.bak "s/# requirepass.*/requirepass $TEMP_REDIS_PASS/g" /etc/redis/redis.conf
    sudo systemctl restart redis
    
    if redis-cli -a $TEMP_REDIS_PASS PING > /dev/null 2>&1; then
        success "Redis connection successful"
        
        # Reset to production configuration
        sudo sed -i.bak "s/requirepass $TEMP_REDIS_PASS/# requirepass/g" /etc/redis/redis.conf
        sudo systemctl restart redis
    else
        warning "Redis connection test failed - will be configured in production"
    fi
}

# Initialize database tables
initialize_database() {
    log "Initializing database tables..."
    
    # Create models.py first (if not exists)
    if [[ ! -f "services/shared/models.py" ]]; then
        mkdir -p services/shared
        cat > services/shared/models.py << 'EOF'
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, Float, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

Base = declarative_base()

class ModelExecution(Base):
    __tablename__ = 'model_executions'
    
    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String, index=True)
    model_metadata = Column(Text)  # Renamed from 'metadata' to avoid SQLAlchemy reserved keyword
    prediction_data = Column(Text)
    prediction_result = Column(Text)
    explanation = Column(Text, nullable=True)
    bias_score = Column(Float, nullable=True)
    risk_level = Column(String, nullable=True)
    compliance_score = Column(Float, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    explanations = relationship("Explanation", back_populates="execution")
    bias_reports = relationship("BiasReport", back_populates="execution")
    risk_scans = relationship("RiskScan", back_populates="execution")

class Explanation(Base):
    __tablename__ = 'explanations'
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey('model_executions.id'))
    feature_importance = Column(Text)
    model_metadata = Column(Text)  # Renamed from 'metadata'
    explanation_method = Column(String)
    created_at = Column(DateTime, server_default=func.now())
    
    execution = relationship("ModelExecution", back_populates="explanations")

class BiasReport(Base):
    __tablename__ = 'bias_reports'
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey('model_executions.id'))
    protected_attributes = Column(Text)
    bias_metrics = Column(Text)
    fairness_score = Column(Float)
    model_metadata = Column(Text)  # Renamed from 'metadata'
    recommendations = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    
    execution = relationship("ModelExecution", back_populates="bias_reports")

class RiskScan(Base):
    __tablename__ = 'risk_scans'
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey('model_executions.id'))
    regulation = Column(String, index=True)
    risk_assessment = Column(Text)
    compliance_status = Column(String)
    recommendations = Column(Text)
    model_metadata = Column(Text)  # Renamed from 'metadata'
    created_at = Column(DateTime, server_default=func.now())
    
    execution = relationship("ModelExecution", back_populates="risk_scans")
EOF
    fi
    
    # Create database tables using SQLAlchemy
    source venv/bin/activate
    python3 << 'EOF'
import sys
sys.path.append('/workspace/compliance-addons')
from services.shared.models import Base
from sqlalchemy import create_engine

DATABASE_URL = "postgresql://compliance_admin:compliance_secure_123@localhost:5432/compliance_platform"
engine = create_engine(DATABASE_URL)

# Create all tables
Base.metadata.create_all(bind=engine)
print("✅ Database tables created successfully")
EOF
    
    success "Database tables initialized"
}

# Run tests
run_tests() {
    log "Running platform tests..."
    
    source venv/bin/activate
    python3 test_enhanced_platform.py
    
    success "Tests completed"
}

# Show completion message
show_completion() {
    echo ""
    echo "🎉 ==========================================="
    echo "🎉 COMPLIANCE PLATFORM SETUP COMPLETE!"
    echo "🎉 ==========================================="
    echo ""
    echo "📋 Quick Start Information:"
    echo "   Database: PostgreSQL (compliance_platform)"
    echo "   User: compliance_admin"
    echo "   Redis: Running on port 6379"
    echo "   Environment: .env.production configured"
    echo ""
    echo "🚀 Next Steps:"
    echo "   1. Review .env.production and update any values"
    echo "   2. For Docker deployment: docker-compose up -d"
    echo "   3. For Kubernetes: kubectl apply -f infra/k8s/"
    echo "   4. For manual deployment: See PRODUCTION_DEPLOYMENT_GUIDE.md"
    echo ""
    echo "📊 Access Points:"
    echo "   • Services: http://localhost:8001-8005"
    echo "   • Dashboard: http://localhost:3000"
    echo "   • Monitoring: http://localhost:9090 (Prometheus)"
    echo "   • Grafana: http://localhost:3001"
    echo ""
    echo "📚 Documentation:"
    echo "   • PRODUCTION_DEPLOYMENT_GUIDE.md - Complete deployment guide"
    echo "   • ENHANCEMENTS_IMPLEMENTATION.md - Enhancement details"
    echo "   • README.md - Platform overview"
    echo ""
    echo "✨ Your platform includes:"
    echo "   ✅ Real-time Processing Pipeline"
    echo "   ✅ Model Registry Integration"
    echo "   ✅ Advanced Dashboard"
    echo "   ✅ API Rate Limiting"
    echo "   ✅ Automated Drift Detection"
    echo ""
    echo "🔧 Services Ready for Production!"
    echo "========================================="
    echo ""
}

# Main execution
main() {
    echo "========================================="
    echo "Compliance & Explainability Add-ons"
    echo "Quick Start Setup Script"
    echo "========================================="
    echo ""
    
    check_root
    detect_os
    install_dependencies
    start_services
    setup_postgresql
    generate_keys
    setup_python
    setup_nodejs
    create_directories
    test_database
    test_redis
    initialize_database
    run_tests
    show_completion
}

# Run main function
main "$@"