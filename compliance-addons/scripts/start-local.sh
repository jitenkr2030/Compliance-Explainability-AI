#!/bin/bash

# Compliance & Explainability Add-ons Platform - Local Development Startup Script
# This script starts all microservices locally for development and testing

set -e

echo "🚀 Starting Compliance & Explainability Add-ons Platform"
echo "======================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed. Please install Python 3.11 or higher."
    exit 1
fi

# Check Python version
PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
if ! python3 -c "import sys; exit(0 if sys.version_info >= (3, 11) else 1)"; then
    print_error "Python 3.11+ is required. Found Python $PYTHON_VERSION"
    exit 1
fi

print_status "Python version: $PYTHON_VERSION ✓"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    print_status "Creating virtual environment..."
    python3 -m venv venv
    print_warning "Virtual environment created. Activate it with: source venv/bin/activate"
fi

# Install dependencies
print_status "Installing dependencies..."
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
else
    print_error "requirements.txt not found!"
    exit 1
fi

# Create necessary directories
print_status "Creating necessary directories..."
mkdir -p logs
mkdir -p data
mkdir -p audit_logs
mkdir -p models

# Set environment variables for development
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
export COMPLIANCE_ENV="development"
export DATABASE_URL="sqlite:///./compliance_dev.db"
export REDIS_URL="redis://localhost:6379/0"

# Create a simple .env file if it doesn't exist
if [ ! -f ".env" ]; then
    print_status "Creating .env file..."
    cat > .env << EOF
# Compliance Platform Development Configuration
COMPLIANCE_ENV=development
DATABASE_URL=sqlite:///./compliance_dev.db
REDIS_URL=redis://localhost:6379/0
AUDIT_LOG_DIR=./audit_logs

# JWT Configuration (development only)
JWT_SECRET=dev-secret-key-change-in-production
PUBLIC_KEY_PEM=-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----

# Service URLs (local development)
XAI_SERVICE_URL=http://localhost:8001
BIAS_SERVICE_URL=http://localhost:8002
RISK_SERVICE_URL=http://localhost:8003
DASHBOARD_SERVICE_URL=http://localhost:8004
DP_ACCOUNTING_SERVICE_URL=http://localhost:8005
AUDIT_LOG_SERVICE_URL=http://localhost:8006
EOF
    print_warning "Created .env file. Please review and update configuration as needed."
fi

# Function to start a service
start_service() {
    local service_name=$1
    local port=$2
    local command=$3
    
    print_status "Starting $service_name on port $port..."
    
    # Check if port is already in use
    if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1; then
        print_warning "Port $port is already in use. $service_name may already be running."
        return 0
    fi
    
    # Start the service in background
    nohup python3 $command > "logs/${service_name}.log" 2>&1 &
    local pid=$!
    echo $pid > "logs/${service_name}.pid"
    
    # Wait a moment for service to start
    sleep 2
    
    # Check if service started successfully
    if curl -f "http://localhost:$port/health" >/dev/null 2>&1; then
        print_status "$service_name started successfully (PID: $pid)"
    else
        print_error "$service_name failed to start. Check logs/logs/${service_name}.log"
    fi
}

# Function to stop all services
stop_services() {
    print_status "Stopping all services..."
    
    for pidfile in logs/*.pid; do
        if [ -f "$pidfile" ]; then
            local pid=$(cat "$pidfile")
            local service=$(basename "$pidfile" .pid)
            if kill -0 $pid 2>/dev/null; then
                print_status "Stopping $service (PID: $pid)..."
                kill $pid
                rm -f "$pidfile"
            fi
        fi
    done
    
    print_status "All services stopped."
}

# Function to show service status
show_status() {
    print_status "Service Status:"
    echo "================"
    
    local services=(
        "xai-service:8001"
        "bias-service:8002"
        "risk-service:8003"
        "dashboard-service:8004"
        "dp-accounting-service:8005"
        "audit-log-service:8006"
    )
    
    for service_port in "${services[@]}"; do
        local service=$(echo $service_port | cut -d: -f1)
        local port=$(echo $service_port | cut -d: -f2)
        
        if curl -f "http://localhost:$port/health" >/dev/null 2>&1; then
            echo -e "  ${GREEN}✓${NC} $service (Port $port) - Running"
        else
            echo -e "  ${RED}✗${NC} $service (Port $port) - Not responding"
        fi
    done
}

# Function to show logs
show_logs() {
    local service=$1
    if [ -f "logs/${service}.log" ]; then
        tail -f "logs/${service}.log"
    else
        print_error "Log file not found: logs/${service}.log"
    fi
}

# Function to cleanup
cleanup() {
    print_warning "Shutting down services..."
    stop_services
    print_status "Cleanup complete."
    exit 0
}

# Set trap for cleanup
trap cleanup SIGINT SIGTERM

# Parse command line arguments
case "${1:-start}" in
    "start")
        print_status "Starting all services..."
        
        # Start all services
        start_service "xai-service" 8001 "services/xai/main.py" &
        start_service "bias-service" 8002 "services/bias/main.py" &
        start_service "risk-service" 8003 "services/risk/main.py" &
        start_service "dashboard-service" 8004 "services/dashboard/main.py" &
        start_service "dp-accounting-service" 8005 "services/dp_accounting/main.py" &
        start_service "audit-log-service" 8006 "services/auditlog/main.py" &
        
        # Wait for all services to start
        wait
        
        echo ""
        print_status "All services started!"
        echo ""
        print_status "🎯 Service URLs:"
        echo "  📊 Dashboard:     http://localhost:8004/dashboard"
        echo "  🔍 XAI Service:   http://localhost:8001/docs"
        echo "  ⚖️  Bias Service:  http://localhost:8002/docs"
        echo "  ⚠️  Risk Service: http://localhost:8003/docs"
        echo "  🛡️  DP Service:   http://localhost:8005/docs"
        echo "  📝 Audit Service: http://localhost:8006/docs"
        echo ""
        print_status "📚 API Documentation:"
        echo "  Swagger UI: http://localhost:8001/docs (XAI Service)"
        echo "  ReDoc:      http://localhost:8001/redoc"
        echo ""
        print_status "🧪 Testing the Platform:"
        echo "  curl http://localhost:8001/health"
        echo "  curl http://localhost:8002/health"
        echo "  curl http://localhost:8003/health"
        echo ""
        print_warning "Press Ctrl+C to stop all services"
        
        # Show continuous status
        while true; do
            sleep 30
            show_status
        done
        ;;
        
    "stop")
        stop_services
        ;;
        
    "status")
        show_status
        ;;
        
    "logs")
        show_logs "${2:-dashboard-service}"
        ;;
        
    "restart")
        stop_services
        sleep 2
        $0 start
        ;;
        
    "clean")
        print_warning "Cleaning up..."
        stop_services
        rm -f compliance_dev.db
        rm -rf logs/*.log
        rm -rf logs/*.pid
        print_status "Cleanup complete."
        ;;
        
    "test")
        print_status "Running platform tests..."
        
        # Test all service health endpoints
        local services=("8001" "8002" "8003" "8004" "8005" "8006")
        for port in "${services[@]}"; do
            if curl -f "http://localhost:$port/health" >/dev/null 2>&1; then
                echo -e "  ${GREEN}✓${NC} Service on port $port is healthy"
            else
                echo -e "  ${RED}✗${NC} Service on port $port is not responding"
            fi
        done
        ;;
        
    "demo")
        print_status "Running demo script..."
        
        # Create a simple demo script
        cat > demo_script.py << 'EOF'
#!/usr/bin/env python3
"""Demo script to test the compliance platform"""

import requests
import json
import time

def test_xai_service():
    """Test XAI service with a simple explanation"""
    print("Testing XAI Service...")
    
    url = "http://localhost:8001/v1/explain"
    data = {
        "model_id": "demo-model",
        "input_features": {
            "age": 25,
            "income": 50000,
            "credit_score": 750
        },
        "explain_method": "shap"
    }
    
    try:
        response = requests.post(url, json=data)
        if response.status_code == 200:
            result = response.json()
            print(f"  ✓ Explanation generated: {result.get('explanation_id', 'N/A')}")
            return True
        else:
            print(f"  ✗ XAI service error: {response.status_code}")
            return False
    except Exception as e:
        print(f"  ✗ XAI service connection failed: {e}")
        return False

def test_bias_service():
    """Test bias detection service"""
    print("Testing Bias Detection Service...")
    
    url = "http://localhost:8002/v1/bias/scan"
    data = {
        "model_id": "demo-model",
        "protected_attribute": "age",
        "dataset_data": [
            {"age": 25, "income": 50000, "approved": 1},
            {"age": 45, "income": 75000, "approved": 1},
            {"age": 35, "income": 60000, "approved": 0}
        ],
        "threshold": 0.8
    }
    
    try:
        response = requests.post(url, json=data)
        if response.status_code == 200:
            result = response.json()
            print(f"  ✓ Bias scan completed: {result.get('scan_id', 'N/A')}")
            return True
        else:
            print(f"  ✗ Bias service error: {response.status_code}")
            return False
    except Exception as e:
        print(f"  ✗ Bias service connection failed: {e}")
        return False

def test_risk_service():
    """Test risk monitoring service"""
    print("Testing Risk Monitoring Service...")
    
    url = "http://localhost:8003/v1/risk/scan"
    data = {
        "model_id": "demo-model",
        "scan_type": "data_drift",
        "thresholds": {"drift_threshold": 0.3}
    }
    
    try:
        response = requests.post(url, json=data)
        if response.status_code == 200:
            result = response.json()
            print(f"  ✓ Risk scan completed: {result.get('scan_id', 'N/A')}")
            return True
        else:
            print(f"  ✗ Risk service error: {response.status_code}")
            return False
    except Exception as e:
        print(f"  ✗ Risk service connection failed: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Compliance Platform Demo")
    print("==========================")
    
    # Wait for services to be ready
    time.sleep(2)
    
    tests = [
        test_xai_service,
        test_bias_service,
        test_risk_service
    ]
    
    passed = 0
    for test in tests:
        if test():
            passed += 1
    
    print(f"\nDemo completed: {passed}/{len(tests)} tests passed")
    
    if passed == len(tests):
        print("🎉 All services are working correctly!")
    else:
        print("⚠️  Some services may need attention")
EOF
        
        python3 demo_script.py
        rm -f demo_script.py
        ;;
        
    "help"|"-h"|"--help")
        echo "Compliance & Explainability Platform - Local Development Script"
        echo ""
        echo "Usage: $0 [COMMAND]"
        echo ""
        echo "Commands:"
        echo "  start     Start all services (default)"
        echo "  stop      Stop all services"
        echo "  status    Show service status"
        echo "  restart   Restart all services"
        echo "  logs      Show logs for service (default: dashboard)"
        echo "  clean     Clean up logs and database"
        echo "  test      Test all service health endpoints"
        echo "  demo      Run demo script to test functionality"
        echo "  help      Show this help message"
        echo ""
        echo "Examples:"
        echo "  $0 start              # Start all services"
        echo "  $0 logs xai-service   # Show XAI service logs"
        echo "  $0 status             # Check service status"
        echo ""
        echo "Environment Variables:"
        echo "  COMPLIANCE_ENV        Environment (development/production)"
        echo "  DATABASE_URL         Database connection string"
        echo "  REDIS_URL            Redis connection string"
        echo "  AUDIT_LOG_DIR        Directory for audit logs"
        ;;
        
    *)
        print_error "Unknown command: $1"
        echo "Use '$0 help' for available commands"
        exit 1
        ;;
esac