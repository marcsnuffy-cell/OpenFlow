import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { CredentialsPage } from './pages/CredentialsPage';
import { DocsPage } from './pages/DocsPage';
import { ExecutionsPage } from './pages/ExecutionsPage';
import { ExtensionsPage } from './pages/ExtensionsPage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { OverviewPage } from './pages/OverviewPage';
import { SettingsPage } from './pages/SettingsPage';
import { StudioPage } from './pages/StudioPage';
import { TemplatesPage } from './pages/TemplatesPage';
import { VariablesPage } from './pages/VariablesPage';
import { WorkflowsPage } from './pages/WorkflowsPage';

export const App: React.FC = () => (
  <BrowserRouter>
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/workflows" element={<WorkflowsPage />} />
        <Route path="/studio" element={<StudioPage />} />
        <Route path="/studio/:workflowId" element={<StudioPage />} />
        <Route path="/executions" element={<ExecutionsPage />} />
        <Route path="/integrations" element={<IntegrationsPage />} />
        <Route path="/templates" element={<TemplatesPage />} />
        <Route path="/credentials" element={<CredentialsPage />} />
        <Route path="/variables" element={<VariablesPage />} />
        <Route path="/extensions" element={<ExtensionsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/docs" element={<DocsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  </BrowserRouter>
);

export default App;
