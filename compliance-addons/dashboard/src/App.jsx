import React, { useState, useEffect } from 'react';
import { Dashboard, Layout, Button, Card, Select, Input, Alert, Tabs, Tab, Modal, Table, Badge, Progress, Icon } from '@mui/material';
import { 
  Dashboard as DashboardIcon,
  BarChart,
  Security,
  Timeline,
  Settings,
  Warning,
  CheckCircle,
  Error
} from '@mui/icons-material';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  BarChart as RechartsBarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ScatterChart,
  Scatter
} from 'recharts';

// Simulated API calls
const api = {
  getDashboardData: () => Promise.resolve({
    models: [
      { id: 'model-1', name: 'Credit Scoring Model', status: 'active', accuracy: 0.92, drift: 0.03, bias: 0.05 },
      { id: 'model-2', name: 'Fraud Detection Model', status: 'warning', accuracy: 0.87, drift: 0.08, bias: 0.12 },
      { id: 'model-3', name: 'Customer Churn Model', status: 'active', accuracy: 0.89, drift: 0.02, bias: 0.04 }
    ],
    compliance: {
      score: 0.85,
      frameworks: [
        { name: 'GDPR', status: 'compliant', score: 0.90 },
        { name: 'RBI', status: 'warning', score: 0.75 },
        { name: 'FDA', status: 'compliant', score: 0.95 }
      ]
    },
    metrics: {
      predictions_today: 15420,
      explanations_generated: 892,
      bias_scans: 3,
      drift_detections: 1
    },
    timeSeriesData: Array.from({ length: 30 }, (_, i) => ({
      date: new Date(Date.now() - (29 - i) * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
      predictions: Math.floor(Math.random() * 5000) + 10000,
      drift_score: Math.random() * 0.1,
      bias_score: Math.random() * 0.15,
      accuracy: 0.85 + Math.random() * 0.1
    }))
  }),
  getAlerts: () => Promise.resolve([
    { id: 1, type: 'drift', severity: 'medium', message: 'Data drift detected in model-2', timestamp: '2025-12-05T14:30:00Z' },
    { id: 2, type: 'bias', severity: 'high', message: 'Bias threshold exceeded in customer churn model', timestamp: '2025-12-05T12:15:00Z' },
    { id: 3, type: 'compliance', severity: 'low', message: 'RBI compliance score below target', timestamp: '2025-12-05T09:00:00Z' }
  ])
};

// Dashboard Widget Components
const ModelStatusWidget = ({ models }) => (
  <Card sx={{ p: 2 }}>
    <h3><DashboardIcon sx={{ mr: 1 }} />Model Status Overview</h3>
    <Table>
      <thead>
        <tr>
          <th>Model Name</th>
          <th>Status</th>
          <th>Accuracy</th>
          <th>Drift Score</th>
          <th>Bias Score</th>
        </tr>
      </thead>
      <tbody>
        {models.map(model => (
          <tr key={model.id}>
            <td>{model.name}</td>
            <td>
              <Badge 
                color={model.status === 'active' ? 'success' : 'warning'}
                variant="dot"
              >
                {model.status.toUpperCase()}
              </Badge>
            </td>
            <td><Progress value={model.accuracy * 100} /></td>
            <td>{model.drift.toFixed(3)}</td>
            <td>{model.bias.toFixed(3)}</td>
          </tr>
        ))}
      </tbody>
    </Table>
  </Card>
);

const ComplianceScoreWidget = ({ compliance }) => (
  <Card sx={{ p: 2 }}>
    <h3><Security sx={{ mr: 1 }} />Compliance Score</h3>
    <div style={{ textAlign: 'center', margin: '20px 0' }}>
      <div style={{ fontSize: '48px', fontWeight: 'bold', color: compliance.score > 0.8 ? '#4caf50' : '#ff9800' }}>
        {(compliance.score * 100).toFixed(1)}%
      </div>
      <div>Overall Compliance Score</div>
    </div>
    <RadarChart data={compliance.frameworks}>
      <PolarGrid />
      <PolarAngleAxis dataKey="name" />
      <PolarRadiusAxis angle={90} domain={[0, 1]} />
      <Radar
        name="Score"
        dataKey="score"
        stroke="#8884d8"
        fill="#8884d8"
        fillOpacity={0.6}
      />
      <Tooltip />
    </RadarChart>
  </Card>
);

const PredictionTrendsWidget = ({ timeSeriesData }) => (
  <Card sx={{ p: 2 }}>
    <h3><BarChart sx={{ mr: 1 }} />Prediction Trends</h3>
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={timeSeriesData}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="date" />
        <YAxis />
        <Tooltip />
        <Legend />
        <Line type="monotone" dataKey="predictions" stroke="#8884d8" name="Predictions" />
        <Line type="monotone" dataKey="accuracy" stroke="#82ca9d" name="Accuracy" />
      </LineChart>
    </ResponsiveContainer>
  </Card>
);

const AlertsWidget = ({ alerts }) => (
  <Card sx={{ p: 2 }}>
    <h3><Warning sx={{ mr: 1 }} />Recent Alerts</h3>
    {alerts.map(alert => (
      <Alert 
        key={alert.id}
        severity={alert.severity}
        sx={{ mb: 1 }}
      >
        <strong>{alert.type.toUpperCase()}</strong>: {alert.message}
        <div style={{ fontSize: '0.8em', opacity: 0.7 }}>
          {new Date(alert.timestamp).toLocaleString()}
        </div>
      </Alert>
    ))}
  </Card>
);

const BiasDetectionWidget = ({ timeSeriesData }) => (
  <Card sx={{ p: 2 }}>
    <h3>Bias Detection</h3>
    <ResponsiveContainer width="100%" height={250}>
      <LineChart data={timeSeriesData}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="date" />
        <YAxis domain={[0, 0.2]} />
        <Tooltip />
        <Legend />
        <Line type="monotone" dataKey="bias_score" stroke="#ff7300" name="Bias Score" />
      </LineChart>
    </ResponsiveContainer>
  </Card>
);

const DriftDetectionWidget = ({ timeSeriesData }) => (
  <Card sx={{ p: 2 }}>
    <h3>Drift Detection</h3>
    <ResponsiveContainer width="100%" height={250}>
      <ScatterChart data={timeSeriesData}>
        <CartesianGrid />
        <XAxis dataKey="drift_score" name="Drift Score" />
        <YAxis dataKey="bias_score" name="Bias Score" />
        <Tooltip cursor={{ strokeDasharray: '3 3' }} />
        <Scatter name="Models" dataKey="bias_score" fill="#8884d8" />
      </ScatterChart>
    </ResponsiveContainer>
  </Card>
);

const MetricsOverviewWidget = ({ metrics }) => (
  <Card sx={{ p: 2 }}>
    <h3>Today's Metrics</h3>
    <div style={{ display: 'flex', gap: '20px', flexWrap: 'wrap' }}>
      <div style={{ textAlign: 'center' }}>
        <div style={{ fontSize: '24px', fontWeight: 'bold' }}>{metrics.predictions_today.toLocaleString()}</div>
        <div>Predictions</div>
      </div>
      <div style={{ textAlign: 'center' }}>
        <div style={{ fontSize: '24px', fontWeight: 'bold' }}>{metrics.explanations_generated}</div>
        <div>Explanations</div>
      </div>
      <div style={{ textAlign: 'center' }}>
        <div style={{ fontSize: '24px', fontWeight: 'bold' }}>{metrics.bias_scans}</div>
        <div>Bias Scans</div>
      </div>
      <div style={{ textAlign: 'center' }}>
        <div style={{ fontSize: '24px', fontWeight: 'bold' }}>{metrics.drift_detections}</div>
        <div>Drift Detections</div>
      </div>
    </div>
  </Card>
);

// Main Dashboard Component
const ComplianceDashboard = () => {
  const [dashboardData, setDashboardData] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [selectedTab, setSelectedTab] = useState('overview');
  const [selectedModel, setSelectedModel] = useState('all');
  const [dashboardLayout, setDashboardLayout] = useState([
    'ModelStatusWidget',
    'ComplianceScoreWidget',
    'MetricsOverviewWidget',
    'PredictionTrendsWidget',
    'AlertsWidget'
  ]);

  useEffect(() => {
    const loadDashboard = async () => {
      try {
        const [data, alertData] = await Promise.all([
          api.getDashboardData(),
          api.getAlerts()
        ]);
        setDashboardData(data);
        setAlerts(alertData);
      } catch (error) {
        console.error('Failed to load dashboard:', error);
      }
    };

    loadDashboard();
    
    // Set up real-time updates every 30 seconds
    const interval = setInterval(loadDashboard, 30000);
    return () => clearInterval(interval);
  }, []);

  if (!dashboardData) {
    return <div>Loading dashboard...</div>;
  }

  const renderOverview = () => (
    <div className="dashboard-grid">
      <MetricsOverviewWidget metrics={dashboardData.metrics} />
      <ModelStatusWidget models={dashboardData.models} />
      <ComplianceScoreWidget compliance={dashboardData.compliance} />
      <PredictionTrendsWidget timeSeriesData={dashboardData.timeSeriesData} />
      <AlertsWidget alerts={alerts} />
    </div>
  );

  const renderBiasMonitoring = () => (
    <div className="dashboard-grid">
      <BiasDetectionWidget timeSeriesData={dashboardData.timeSeriesData} />
      <ComplianceScoreWidget compliance={dashboardData.compliance} />
      <AlertsWidget alerts={alerts.filter(a => a.type === 'bias')} />
    </div>
  );

  const renderDriftMonitoring = () => (
    <div className="dashboard-grid">
      <DriftDetectionWidget timeSeriesData={dashboardData.timeSeriesData} />
      <PredictionTrendsWidget timeSeriesData={dashboardData.timeSeriesData} />
      <AlertsWidget alerts={alerts.filter(a => a.type === 'drift')} />
    </div>
  );

  const renderCompliance = () => (
    <div className="dashboard-grid">
      <ComplianceScoreWidget compliance={dashboardData.compliance} />
      <AlertsWidget alerts={alerts.filter(a => a.type === 'compliance')} />
    </div>
  );

  const renderTabContent = () => {
    switch (selectedTab) {
      case 'overview':
        return renderOverview();
      case 'bias':
        return renderBiasMonitoring();
      case 'drift':
        return renderDriftMonitoring();
      case 'compliance':
        return renderCompliance();
      default:
        return renderOverview();
    }
  };

  return (
    <div className="compliance-dashboard">
      <header className="dashboard-header">
        <h1>Compliance & Explainability Dashboard</h1>
        <div className="dashboard-controls">
          <Select 
            value={selectedModel} 
            onChange={(e) => setSelectedModel(e.target.value)}
            size="small"
          >
            <option value="all">All Models</option>
            {dashboardData.models.map(model => (
              <option key={model.id} value={model.id}>{model.name}</option>
            ))}
          </Select>
          <Button variant="outlined" startIcon={<Settings />}>
            Customize
          </Button>
        </div>
      </header>

      <Tabs value={selectedTab} onChange={(e, newValue) => setSelectedTab(newValue)}>
        <Tab value="overview" label="Overview" icon={<DashboardIcon />} />
        <Tab value="bias" label="Bias Detection" icon={<Security />} />
        <Tab value="drift" label="Drift Monitoring" icon={<Timeline />} />
        <Tab value="compliance" label="Compliance" icon={<CheckCircle />} />
      </Tabs>

      <main className="dashboard-content">
        {renderTabContent()}
      </main>

      <footer className="dashboard-footer">
        <div>Last updated: {new Date().toLocaleString()}</div>
        <div>Compliance Score: {(dashboardData.compliance.score * 100).toFixed(1)}%</div>
      </footer>
    </div>
  );
};

export default ComplianceDashboard;