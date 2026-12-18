import React, { useState, useEffect } from "react";
import { Settings, Cpu, Server, Globe, RefreshCw, Trash2 } from "lucide-react";
import { api } from "../services/api";

export default function SettingsPage() {
  const [modelStatus, setModelStatus] = useState(null);
  const [regionStatus, setRegionStatus] = useState(null);
  const [llmConfig, setLlmConfig] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadSettings = async () => {
    try {
      const [mRes, rRes, lRes] = await Promise.all([
        api.getDetectionStatus(),
        api.getRegionStatus(),
        api.getIncidentConfigStatus(),
      ]);
      setModelStatus(mRes.data);
      setRegionStatus(rRes.data);
      setLlmConfig(lRes.data);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleReloadRegion = async () => {
    setBusy(true);
    try {
      await api.bootstrapRegion({
        city: regionStatus?.city_name || "Coimbatore, Tamil Nadu, India",
        include_operational_scenario: true,
        sync_feeds: true,
      });
      await loadSettings();
      window.dispatchEvent(new CustomEvent("disaster-live-update", { detail: { type: "REGION_UPDATED" } }));
      alert("Regional OSM roads, facilities, and live feeds reloaded!");
    } catch (e) {
      alert("Error reloading region: " + (e.response?.data?.detail || e.message));
    } finally {
      setBusy(false);
    }
  };

  const handleResetClean = async () => {
    if (!window.confirm("Clear all operational rows (reset to empty 0-row benchmark state)?")) return;
    setBusy(true);
    try {
      await api.resetCleanState();
      await loadSettings();
      window.dispatchEvent(new CustomEvent("disaster-live-update", { detail: { type: "STATE_RESET" } }));
      alert("Database reset to clean 0-row state.");
    } catch (e) {
      alert("Error resetting database");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div>
        <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Settings size={22} color="#94a3b8" /> System Configuration
        </h1>
        <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          IEEE Disaster Relief Platform Specifications &bull; Edge Inference Status &bull; Environment Parameters
        </p>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem" }}>
        {/* AI & YOLO Status */}
        <div className="card">
          <div className="card-header">
            <div className="card-title">
              <Cpu size={18} color="#06b6d4" />
              AI Perception & Inference Engine
            </div>
          </div>
          <div style={{ fontSize: "0.85rem", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div>
              <strong>Weights Location: </strong>
              <span style={{ fontFamily: "var(--font-mono)" }}>{modelStatus?.model_path || "ml/models/yolov8n.pt"}</span>
            </div>
            <div>
              <strong>Engine Status: </strong>
              <span className={`badge ${modelStatus?.weights_loaded ? "badge-safe" : "badge-warning"}`}>
                {modelStatus?.weights_loaded ? "OPERATIONAL (YOLOv8 Active)" : "WEIGHTS NOT CONFIGURED"}
              </span>
            </div>
            <div>
              <strong>Supported Target Classes: </strong>
              <div style={{ display: "flex", gap: "0.25rem", flexWrap: "wrap", marginTop: "0.35rem" }}>
                {modelStatus?.supported_classes?.map(c => (
                  <span key={c} className="badge badge-neutral" style={{ fontSize: "0.7rem" }}>{c}</span>
                ))}
              </div>
            </div>
            <div style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>
              {modelStatus?.message}
            </div>
          </div>
        </div>

        {/* Operational Security & Architecture */}
        <div className="card">
          <div className="card-header">
            <div className="card-title">
              <Server size={18} color="#3b82f6" />
              Platform Architecture
            </div>
          </div>
          <div style={{ fontSize: "0.85rem", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            <div><strong>Framework: </strong>IEEE Decision-Support Edge-Cloud Architecture</div>
            <div><strong>Backend: </strong>FastAPI + SQLAlchemy + Pydantic v2</div>
            <div><strong>Frontend: </strong>React.js (Vite) + Leaflet OpenStreetMap</div>
            <div><strong>Routing Engine: </strong>Dijkstra & A* (G=V,E Graph Passability)</div>
            <div><strong>Safety Engine: </strong>8 Deterministic Rules (Physical Constraint Authority)</div>
            <div>
              <strong>AI Coordinator LLM: </strong>
              {llmConfig?.configured ? `${llmConfig.provider} (${llmConfig.model}) — Configured` : "Not Configured (Rule Fallback)"}
            </div>
            <div>
              <strong>Active Region: </strong>
              {regionStatus?.city_name || "Unset"} ({regionStatus?.counts?.roads || 0} OSM roads, {regionStatus?.counts?.disasters || 0} disasters)
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <Globe size={18} color="#10b981" />
            Live Geospatial Data & Benchmark Controls
          </div>
        </div>
        <p style={{ fontSize: "0.82rem", color: "var(--text-secondary)", marginBottom: "1rem" }}>
          Reload real OpenStreetMap street networks (OSRM), local emergency facilities (Photon/Nominatim), and live USGS/GDACS/Open-Meteo feeds, or reset to a clean empty database state.
        </p>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-primary" onClick={handleReloadRegion} disabled={busy}>
            <RefreshCw size={15} /> Reload Live Regional Data
          </button>
          <button type="button" className="btn btn-danger" onClick={handleResetClean} disabled={busy}>
            <Trash2 size={15} /> Reset to Clean Empty State
          </button>
        </div>
      </div>
    </div>
  );
}
