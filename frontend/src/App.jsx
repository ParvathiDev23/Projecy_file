import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import DashboardLayout from "./layouts/DashboardLayout";
import DashboardPage from "./pages/DashboardPage";
import AIIncidentCoordinatorPage from "./pages/AIIncidentCoordinatorPage";
import LiveMapPage from "./pages/LiveMapPage";
import DisastersPage from "./pages/DisastersPage";
import HazardsPage from "./pages/HazardsPage";
import MissionsPage from "./pages/MissionsPage";
import MissionDetailPage from "./pages/MissionDetailPage";
import RoutesPage from "./pages/RoutesPage";
import VolunteersPage from "./pages/VolunteersPage";
import VehiclesPage from "./pages/VehiclesPage";
import SuppliesPage from "./pages/SuppliesPage";
import DetectionPage from "./pages/DetectionPage";
import AlertsPage from "./pages/AlertsPage";
import SyncPage from "./pages/SyncPage";
import FieldAppPage from "./pages/FieldAppPage";
import SettingsPage from "./pages/SettingsPage";
import CoordinationPage from "./pages/CoordinationPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import AuditPage from "./pages/AuditPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<DashboardLayout />}>
          <Route index element={<DashboardPage />} />
          <Route path="coordinator" element={<AIIncidentCoordinatorPage />} />
          <Route path="map" element={<LiveMapPage />} />
          <Route path="disasters" element={<DisastersPage />} />
          <Route path="disasters/:id" element={<DisastersPage />} />
          <Route path="hazards" element={<HazardsPage />} />
          <Route path="missions" element={<MissionsPage />} />
          <Route path="missions/:id" element={<MissionDetailPage />} />
          <Route path="routes" element={<RoutesPage />} />
          <Route path="roads" element={<Navigate to="/routes" replace />} />
          <Route path="coordination" element={<CoordinationPage />} />
          <Route path="volunteers" element={<VolunteersPage />} />
          <Route path="vehicles" element={<VehiclesPage />} />
          <Route path="supplies" element={<SuppliesPage />} />
          <Route path="detection" element={<DetectionPage />} />
          <Route path="alerts" element={<AlertsPage />} />
          <Route path="sync" element={<SyncPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="audit" element={<AuditPage />} />
          <Route path="field" element={<FieldAppPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
