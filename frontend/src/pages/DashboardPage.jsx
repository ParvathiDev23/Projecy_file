import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Flame,
  AlertTriangle,
  ShieldAlert,
  Truck,
  Users,
  Route,
  CheckCircle,
  XCircle,
  ExternalLink,
  ArrowRight,
  FileSearch,
  ClipboardList,
  Globe,
  CloudRain
} from "lucide-react";
import { api } from "../services/api";
import DisasterMap from "../components/DisasterMap";

export default function DashboardPage() {
  const [analytics, setAnalytics] = useState(null);
  const [disasters, setDisasters] = useState([]);
  const [hazards, setHazards] = useState([]);
  const [missions, setMissions] = useState([]);
  const [roads, setRoads] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [regionStatus, setRegionStatus] = useState(null);
  const [bootstrapping, setBootstrapping] = useState(false);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const loadData = async () => {
    try {
      const [anRes, disRes, hazRes, misRes, roadRes, rtsRes, vehRes, altRes, regRes] = await Promise.all([
        api.getAnalytics(),
        api.getDisasters(),
        api.getHazards(),
        api.getMissions(),
        api.getRoads(),
        api.getRoutes(),
        api.getVehicles(),
        api.getAlerts({ is_read: false }),
        api.getRegionStatus()
      ]);
      setAnalytics(anRes.data);
      setDisasters(disRes.data);
      setHazards(hazRes.data);
      setMissions(misRes.data);
      setRoads(roadRes.data);
      setRoutes(rtsRes.data);
      setVehicles(vehRes.data);
      setAlerts(altRes.data.slice(0, 3));
      setRegionStatus(regRes.data);
    } catch (e) {
      console.error("Dashboard data load error", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const onLive = () => loadData();
    window.addEventListener("disaster-live-update", onLive);
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") {
        loadData();
      }
    }, 8000);
    return () => {
      window.removeEventListener("disaster-live-update", onLive);
      clearInterval(timer);
    };
  }, []);

  const handleQuickBootstrap = async () => {
    setBootstrapping(true);
    try {
      await api.bootstrapRegion({
        city: regionStatus?.city_name || "Coimbatore, Tamil Nadu, India",
        include_operational_scenario: true,
        sync_feeds: true
      });
      await loadData();
    } catch (e) {
      alert("Error loading live city data: " + (e.response?.data?.detail || e.message));
    } finally {
      setBootstrapping(false);
    }
  };

  const handleConfirmHazard = async (hazardId) => {
    try {
      await api.confirmHazard(hazardId, { action: "CONFIRM", review_notes: "Confirmed from Command Dashboard", block_road: true });
      loadData();
    } catch (e) {
      alert("Error confirming hazard");
    }
  };

  const handleRejectHazard = async (hazardId) => {
    try {
      await api.rejectHazard(hazardId, { action: "REJECT", review_notes: "Operator marked as false positive" });
      loadData();
    } catch (e) {
      alert("Error rejecting hazard");
    }
  };

  const handleRoadStatusToggle = async (segmentId, newStatus) => {
    try {
      await api.updateRoadStatus(segmentId, { availability: newStatus, trigger_reroute: true });
      loadData();
    } catch (e) {
      alert("Error toggling road status");
    }
  };

  if (loading) {
    return (
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: "65vh", gap: "1.25rem" }}>
        <img
          src="/assets/logo.png"
          alt="AI Disaster Relief logo"
          style={{
            width: 72,
            height: 72,
            objectFit: "contain",
            borderRadius: "50%",
            boxShadow: "0 0 24px rgba(59, 130, 246, 0.25)"
          }}
        />
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: "1.05rem", fontWeight: 700, color: "var(--text-primary)" }}>
            AI Disaster Relief & Autonomous Routing System
          </div>
          <div style={{ fontSize: "0.8125rem", color: "var(--text-muted)", marginTop: "0.25rem" }}>
            Connecting to Command Operations Hub...
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      {/* Live Regional Weather & Empty Road Prompt */}
      {roads.length === 0 ? (
        <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderColor: "rgba(0, 191, 255, 0.4)", background: "rgba(0, 191, 255, 0.08)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <Globe size={22} color="#00BFFF" />
            <div>
              <strong style={{ fontSize: "0.95rem" }}>Regional Road Network Not Loaded</strong>
              <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
                Load real OpenStreetMap streets, local emergency hubs, fleet, and live USGS/GDACS/Open-Meteo feeds for {regionStatus?.city_name || "Coimbatore"}.
              </div>
            </div>
          </div>
          <button type="button" className="btn btn-primary" onClick={handleQuickBootstrap} disabled={bootstrapping}>
            {bootstrapping ? "Loading OSM Data..." : "Load Real City Data"}
          </button>
        </div>
      ) : regionStatus?.weather?.temperature_c !== undefined && regionStatus?.weather?.temperature_c !== null && (
        <div className="card" style={{ padding: "0.65rem 1rem", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", fontSize: "0.82rem" }}>
            <CloudRain size={17} color="#00E5FF" />
            <strong>{regionStatus.city_name}</strong>
            <span style={{ color: "var(--text-secondary)" }}>
              Temp: {regionStatus.weather.temperature_c}°C &bull; Precip: {regionStatus.weather.precipitation_mm} mm &bull; Wind: {regionStatus.weather.wind_kmh} km/h &bull; River Discharge: {regionStatus.weather.river_discharge_m3s} m³/s
            </span>
          </div>
          <span className={`badge ${regionStatus.weather.flood_risk_level === "CRITICAL" ? "badge-critical" : regionStatus.weather.flood_risk_level === "HIGH" ? "badge-warning" : "badge-safe"}`}>
            FLOOD RISK: {regionStatus.weather.flood_risk_level}
          </span>
        </div>
      )}

      {/* Top Banner / Critical Alerts */}
      {alerts.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {alerts.map((al) => (
            <div
              key={al.alert_id}
              style={{
                background: al.severity === "CRITICAL" ? "rgba(239, 68, 68, 0.15)" : "rgba(245, 158, 11, 0.15)",
                border: `1px solid ${al.severity === "CRITICAL" ? "rgba(239, 68, 68, 0.4)" : "rgba(245, 158, 11, 0.4)"}`,
                borderRadius: "0.5rem",
                padding: "0.75rem 1rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between"
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <AlertTriangle size={18} color={al.severity === "CRITICAL" ? "#ef4444" : "#f59e0b"} />
                <div>
                  <strong style={{ fontSize: "0.875rem", color: al.severity === "CRITICAL" ? "#fca5a5" : "#fde68a" }}>
                    {al.title}
                  </strong>
                  <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)", marginLeft: "0.5rem" }}>
                    {al.message}
                  </span>
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  className="btn btn-secondary"
                  style={{ fontSize: "0.75rem", padding: "0.25rem 0.6rem" }}
                  onClick={() => api.markAlertRead(al.alert_id).then(loadData)}
                >
                  Acknowledge
                </button>
                {al.action_url && (
                  <button
                    className="btn btn-primary"
                    style={{ fontSize: "0.75rem", padding: "0.25rem 0.6rem" }}
                    onClick={() => navigate(al.action_url)}
                  >
                    View
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Main KPI Stat Cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "1rem" }}>
        <div className="card kpi-card kpi-disasters">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", color: "var(--text-secondary)" }}>
            <span style={{ fontSize: "0.8125rem", fontWeight: 700, letterSpacing: "0.02em" }}>ACTIVE DISASTERS</span>
            <Flame size={19} color="#FF4D4D" />
          </div>
          <div style={{ fontSize: "2.1rem", fontWeight: 700, margin: "0.4rem 0 0.1rem", color: "#ffffff", letterSpacing: "-0.02em" }}>
            {disasters.filter(d => d.status === "ACTIVE").length}
          </div>
          <span style={{ fontSize: "0.75rem", color: disasters.length > 0 ? "#f87171" : "var(--text-muted)" }}>
            {disasters.filter(d => d.severity === "CRITICAL").length} Critical Priority
          </span>
        </div>

        <div className="card kpi-card kpi-roads">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", color: "var(--text-secondary)" }}>
            <span style={{ fontSize: "0.8125rem", fontWeight: 700, letterSpacing: "0.02em" }}>ROAD CLOSURES</span>
            <Route size={19} color="#FFB020" />
          </div>
          <div style={{ fontSize: "2.1rem", fontWeight: 700, margin: "0.4rem 0 0.1rem", color: analytics?.roads?.blocked > 0 ? "#FFB020" : "#ffffff", letterSpacing: "-0.02em" }}>
            {analytics?.roads?.blocked || 0}
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            {analytics?.roads?.risky || 0} Risky Segments
          </span>
        </div>

        <div className="card kpi-card kpi-missions">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", color: "var(--text-secondary)" }}>
            <span style={{ fontSize: "0.8125rem", fontWeight: 700, letterSpacing: "0.02em" }}>ACTIVE MISSIONS</span>
            <ShieldAlert size={19} color="#00BFFF" />
          </div>
          <div style={{ fontSize: "2.1rem", fontWeight: 700, margin: "0.4rem 0 0.1rem", color: "#ffffff", letterSpacing: "-0.02em" }}>
            {analytics?.missions?.active || 0}
          </div>
          <span style={{ fontSize: "0.75rem", color: "#60a5fa" }}>
            {analytics?.missions?.completed || 0} Completed Total
          </span>
        </div>

        <div className="card kpi-card kpi-vehicles">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", color: "var(--text-secondary)" }}>
            <span style={{ fontSize: "0.8125rem", fontWeight: 700, letterSpacing: "0.02em" }}>AVAILABLE VEHICLES</span>
            <Truck size={19} color="#00D68F" />
          </div>
          <div style={{ fontSize: "2.1rem", fontWeight: 700, margin: "0.4rem 0 0.1rem", color: "#ffffff", letterSpacing: "-0.02em" }}>
            {vehicles.filter(v => v.availability === "AVAILABLE").length}
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            {vehicles.length} Total Vehicles
          </span>
        </div>

        <div className="card kpi-card kpi-volunteers">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", color: "var(--text-secondary)" }}>
            <span style={{ fontSize: "0.8125rem", fontWeight: 700, letterSpacing: "0.02em" }}>AVAILABLE VOLUNTEERS</span>
            <Users size={19} color="#a855f7" />
          </div>
          <div style={{ fontSize: "2.1rem", fontWeight: 700, margin: "0.4rem 0 0.1rem", color: "#ffffff", letterSpacing: "-0.02em" }}>
            {analytics?.resources?.total_volunteers ? (analytics.resources.total_volunteers - analytics.resources.assigned_volunteers) : 0}
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            {analytics?.resources?.total_volunteers || 0} Total Active Personnel
          </span>
        </div>
      </div>

      {/* Grid: Live Operations Map & Triage Sidebar */}
      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: "1.5rem" }}>
        {/* Live Operations Map */}
        <div className="card map-card-container" style={{ display: "flex", flexDirection: "column", height: "520px", padding: "1rem" }}>
          <div className="card-header" style={{ marginBottom: "0.75rem" }}>
            <div className="card-title">
              <Route size={18} color="#00BFFF" />
              Live Regional Situational Map
            </div>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <Link to="/map" className="btn btn-secondary" style={{ fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}>
                <ExternalLink size={14} /> Fullscreen Map
              </Link>
            </div>
          </div>

          <div style={{ flex: 1, minHeight: 0 }}>
            <DisasterMap
              disasters={disasters}
              hazards={hazards}
              roads={roads}
              missions={missions}
              vehicles={vehicles}
              activeRoutes={routes.filter(r => r.status === "ACTIVE" || r.status === "INVALIDATED")}
              center={regionStatus ? [regionStatus.latitude, regionStatus.longitude] : null}
              onConfirmHazard={handleConfirmHazard}
              onRejectHazard={handleRejectHazard}
              onRoadStatusToggle={handleRoadStatusToggle}
            />
          </div>
        </div>

        {/* Action Panel: Hazard Triage & Dynamic Reroute Watch */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          {/* Unconfirmed AI Hazards Triage */}
          <div className="card panel-hazards" style={{ flex: 1 }}>
            <div className="card-header">
              <div className="card-title">
                <AlertTriangle size={16} color="#FFB020" />
                Pending Hazard Verifications
              </div>
              <span className="badge badge-warning">
                {hazards.filter(h => h.status === "UNCONFIRMED").length} PENDING
              </span>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", maxHeight: "240px", overflowY: "auto" }}>
              {hazards.filter(h => h.status === "UNCONFIRMED").length === 0 ? (
                <div style={{ color: "var(--text-muted)", fontSize: "0.85rem", textAlign: "center", padding: "2rem 1rem", display: "flex", flexDirection: "column", alignItems: "center", gap: "0.6rem" }}>
                  <FileSearch size={38} color="#00BFFF" style={{ opacity: 0.85 }} />
                  <strong style={{ fontSize: "0.95rem", color: "var(--text-primary)" }}>No hazards detected.</strong>
                  <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>AI detections and field reports will appear here.</span>
                </div>
              ) : (
                hazards.filter(h => h.status === "UNCONFIRMED").map((h) => (
                  <div
                    key={h.id}
                    style={{
                      background: "rgba(16, 29, 50, 0.85)",
                      border: "1px solid rgba(0, 191, 255, 0.18)",
                      borderRadius: "0.5rem",
                      padding: "0.6rem 0.75rem"
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.25rem" }}>
                      <strong style={{ fontSize: "0.8125rem", color: "#FFB020" }}>
                        {h.hazard_type.replace('_', ' ').toUpperCase()}
                      </strong>
                      <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                        {(h.confidence * 100).toFixed(0)}% conf
                      </span>
                    </div>
                    <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)", marginBottom: "0.5rem" }}>
                      Road: {h.affected_road_segment_id || "Unassigned"} | Src: {h.source}
                    </div>
                    <div style={{ display: "flex", gap: "0.5rem" }}>
                      <button
                        className="btn btn-success"
                        style={{ fontSize: "0.7rem", padding: "0.2rem 0.5rem", flex: 1 }}
                        onClick={() => handleConfirmHazard(h.id)}
                      >
                        <CheckCircle size={12} /> Confirm & Block
                      </button>
                      <button
                        className="btn btn-danger"
                        style={{ fontSize: "0.7rem", padding: "0.2rem 0.5rem" }}
                        onClick={() => handleRejectHazard(h.id)}
                      >
                        <XCircle size={12} /> Reject
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Quick Mission Dispatch */}
          <div className="card panel-missions">
            <div className="card-header">
              <div className="card-title">
                <ShieldAlert size={16} color="#00BFFF" />
                Active Missions
              </div>
              <Link to="/missions" style={{ fontSize: "0.75rem", color: "#00BFFF", display: "flex", alignItems: "center", gap: "4px" }}>
                All <ArrowRight size={12} />
              </Link>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {missions.length === 0 ? (
                <div style={{ color: "var(--text-muted)", fontSize: "0.85rem", textAlign: "center", padding: "1.75rem 1rem", display: "flex", flexDirection: "column", alignItems: "center", gap: "0.6rem" }}>
                  <ClipboardList size={38} color="#00BFFF" style={{ opacity: 0.85 }} />
                  <strong style={{ fontSize: "0.95rem", color: "var(--text-primary)" }}>No active missions.</strong>
                  <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>Create missions to coordinate relief operations.</span>
                </div>
              ) : (
                missions.slice(0, 3).map((m) => (
                  <div
                    key={m.mission_id}
                    style={{
                      background: "rgba(16, 29, 50, 0.85)",
                      borderRadius: "0.375rem",
                      padding: "0.6rem 0.75rem",
                      fontSize: "0.8125rem",
                      border: "1px solid rgba(0, 191, 255, 0.15)"
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <span style={{ fontWeight: 600 }}>{m.title}</span>
                      <span className={`badge ${m.status === "IN_PROGRESS" ? "badge-safe" : m.status === "REASSIGNED" ? "badge-warning" : "badge-info"}`}>
                        {m.status}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: "0.25rem" }}>
                      Dest: {m.destination_name}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
