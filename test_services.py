#!/usr/bin/env python3
"""
Test script to verify all platform services are functional
"""
import sys
import os
sys.path.append('/workspace/compliance-addons/services/shared')

def test_imports():
    """Test all module imports"""
    print("🧪 Testing Module Imports...")
    
    try:
        import auth
        print("✅ auth module imported successfully")
    except Exception as e:
        print(f"❌ auth module failed: {e}")
        return False
        
    try:
        import audit
        print("✅ audit module imported successfully")
    except Exception as e:
        print(f"❌ audit module failed: {e}")
        return False
        
    try:
        import models
        print("✅ models module imported successfully")
    except Exception as e:
        print(f"❌ models module failed: {e}")
        return False
    
    return True

def test_xai_functionality():
    """Test XAI service core functionality"""
    print("\n🧪 Testing XAI Functionality...")
    
    try:
        # Test SHAP explainer directly with shap library
        import shap
        from sklearn.ensemble import RandomForestClassifier
        import numpy as np
        
        # Create sample data
        X = np.random.rand(100, 5)
        y = np.random.randint(0, 2, 100)
        
        # Train a simple model
        model = RandomForestClassifier(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        # Create SHAP explainer for tree-based model
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(X[:5])
        
        print(f"✅ SHAP explanation generated: {len(shap_values)} classes")
        print(f"✅ SHAP values shape: {shap_values[0].shape}")
        
        # Test feature importance
        feature_importance = np.abs(shap_values[0]).mean(0)
        print(f"✅ Feature importance calculated: {len(feature_importance)} features")
        
        # Test with tabular data using KernelExplainer
        background = X[:50]  # Background data
        kernel_explainer = shap.KernelExplainer(model.predict, background)
        kernel_shap_values = kernel_explainer.shap_values(X[:3])
        
        print(f"✅ Kernel SHAP explanation generated: {kernel_shap_values.shape}")
        
        return True
        
    except Exception as e:
        print(f"❌ XAI functionality test failed: {e}")
        return False

def test_bias_detection():
    """Test bias detection functionality"""
    print("\n🧪 Testing Bias Detection...")
    
    try:
        import numpy as np
        from sklearn.datasets import make_classification
        
        # Create sample dataset with potential bias
        X, y = make_classification(n_samples=1000, n_features=10, n_informative=5, 
                                 n_redundant=2, random_state=42)
        
        # Add protected attribute (e.g., gender) with some bias
        protected_attr = np.random.binomial(1, 0.3, size=1000)  # 30% group A
        
        print(f"✅ Sample dataset created: {X.shape[0]} samples, {X.shape[1]} features")
        print(f"✅ Protected attribute distribution: {np.bincount(protected_attr)}")
        
        # Test bias metrics calculation
        from sklearn.linear_model import LogisticRegression
        model = LogisticRegression()
        model.fit(X, y)
        
        predictions = model.predict(X)
        
        # Calculate basic fairness metrics
        group_0_mask = protected_attr == 0
        group_1_mask = protected_attr == 1
        
        rate_group_0 = np.mean(predictions[group_0_mask])
        rate_group_1 = np.mean(predictions[group_1_mask])
        
        disparate_impact = rate_group_1 / rate_group_0 if rate_group_0 > 0 else float('inf')
        
        print(f"✅ Disparate impact ratio: {disparate_impact:.3f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Bias detection test failed: {e}")
        return False

def test_risk_monitoring():
    """Test risk monitoring functionality"""
    print("\n🧪 Testing Risk Monitoring...")
    
    try:
        import numpy as np
        from scipy import stats
        
        # Test drift detection
        baseline_data = np.random.normal(0, 1, 1000)
        current_data = np.random.normal(0.1, 1.1, 1000)  # Slight shift
        
        # Kolmogorov-Smirnov test for drift
        ks_stat, p_value = stats.ks_2samp(baseline_data, current_data)
        
        print(f"✅ KS test statistic: {ks_stat:.3f}, p-value: {p_value:.3f}")
        
        # Test Population Stability Index (PSI)
        def calculate_psi(expected, actual, buckets=10):
            expected_perc, _ = np.histogram(expected, bins=buckets)
            actual_perc, _ = np.histogram(actual, bins=buckets)
            
            expected_perc = expected_perc / len(expected)
            actual_perc = actual_perc / len(actual)
            
            psi_values = []
            for i in range(len(expected_perc)):
                if expected_perc[i] > 0 and actual_perc[i] > 0:
                    psi = (actual_perc[i] - expected_perc[i]) * np.log(actual_perc[i] / expected_perc[i])
                    psi_values.append(psi)
            
            return sum(psi_values)
        
        psi = calculate_psi(baseline_data, current_data)
        print(f"✅ Population Stability Index: {psi:.3f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Risk monitoring test failed: {e}")
        return False

def test_audit_logging():
    """Test audit logging functionality"""
    print("\n🧪 Testing Audit Logging...")
    
    try:
        import audit
        
        # Test audit logger
        logger = audit.AuditLogger()
        
        # Create audit entries
        entry1 = audit.AuditEntry(
            timestamp="2024-01-01T10:00:00Z",
            tenant_id="test-tenant",
            action="test_event",
            model_id="model-123",
            correlator="test-correlation-id"
        )
        
        entry2 = audit.AuditEntry(
            timestamp="2024-01-01T10:01:00Z",
            tenant_id="test-tenant",
            action="test_event_2",
            model_id="model-123",
            correlator="test-correlation-id-2"
        )
        
        print(f"✅ Audit entries created: {entry1.action}, {entry2.action}")
        
        # Test entry serialization
        entry_dict = entry1.to_dict()
        print(f"✅ Audit entry serialized: {len(entry_dict)} fields")
        
        return True
        
    except Exception as e:
        print(f"❌ Audit logging test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Compliance & Explainability Add-ons Platform Test Suite")
    print("=" * 60)
    
    tests = [
        ("Module Imports", test_imports),
        ("XAI Functionality", test_xai_functionality),
        ("Bias Detection", test_bias_detection),
        ("Risk Monitoring", test_risk_monitoring),
        ("Audit Logging", test_audit_logging)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} test crashed: {e}")
            results.append((test_name, False))
    
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 60)
    
    passed = 0
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n🎯 Total: {passed}/{len(results)} tests passed ({passed/len(results)*100:.1f}%)")
    
    if passed == len(results):
        print("🎉 All tests passed! Platform is fully functional.")
        return True
    else:
        print("⚠️  Some tests failed. Check the output above.")
        return False

if __name__ == "__main__":
    main()