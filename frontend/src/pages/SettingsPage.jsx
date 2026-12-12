import React, { useState, useEffect } from "react";
import { Settings, Cpu, Shield, Server } from "lucide-react";
import { api } from "../services/api";

export default function SettingsPage() {
  const [modelStatus, setModelStatus] = useState(null);

  useEffect(() => {
    api.getDetectionStatus().then(res => setModelStatus(res.data)).catch(console.error);
  }, []);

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
            <div><strong>Database State: </strong>Clean Production State (0 Preloaded/Mock Records)</div>
          </div>
        </div>
      </div>
    </div>
  );
}
