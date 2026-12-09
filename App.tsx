import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './AuthContext';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { NetworkPage } from './pages/NetworkPage';
import { InventoryPage } from './pages/InventoryPage';
import { IntelligencePage } from './pages/IntelligencePage';
import { RequestsAndRedistributionPage } from './pages/RequestsAndRedistributionPage';
import { ProcurementPage } from './pages/ProcurementPage';
import { NotificationsPage, ReportsPage, SettingsPage } from './pages/SecondaryPages';

const ProtectedRoutes: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-600">
        Loading MediGrid AI...
      </div>
    );
  }
  if (!user) {
    return <LoginPage />;
  }

  return (
    <Layout>
      <Routes>
        <Route path="/overview" element={<OverviewPage />} />
        <Route path="/network" element={<NetworkPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/requests" element={<RequestsAndRedistributionPage mode="requests" />} />
        <Route path="/intelligence" element={<IntelligencePage />} />
        <Route path="/redistribution" element={<RequestsAndRedistributionPage mode="redistribution" />} />
        <Route path="/procurement" element={<ProcurementPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </Layout>
  );
};

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ProtectedRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
