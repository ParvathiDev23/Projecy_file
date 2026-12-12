import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, Check, CheckCheck, AlertTriangle, ShieldAlert, Route, Info } from "lucide-react";
import { api } from "../services/api";

export default function AlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [filterSeverity, setFilterSeverity] = useState("ALL");
  const navigate = useNavigate();

  useEffect(() => {
    loadAlerts();
  }, []);

  const loadAlerts = async () => {
    try {
      const res = await api.getAlerts();
      setAlerts(res.data);
    } catch (e) {
      console.error(e);
    }
  };

  const handleMarkRead = async (id) => {
    await api.markAlertRead(id);
    loadAlerts();
  };

  const handleMarkAllRead = async () => {
    await api.markAllAlertsRead();
    loadAlerts();
  };

  const filteredAlerts = filterSeverity === "ALL"
    ? alerts
    : alerts.filter(a => a.severity === filterSeverity);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Bell size={22} color="#ef4444" /> Operational Alert Feed
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            High-Priority Broadcasts &bull; Dynamic Re-routing Notices, Closures, Critical Disasters
          </p>
        </div>
        <button className="btn btn-secondary" onClick={handleMarkAllRead}>
          <CheckCheck size={16} /> Acknowledge All
        </button>
      </div>

      <div style={{ display: "flex", gap: "0.5rem", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
        {["ALL", "CRITICAL", "WARNING", "INFO"].map((st) => (
          <button
            key={st}
            onClick={() => setFilterSeverity(st)}
            className={`btn ${filterSeverity === st ? "btn-primary" : "btn-secondary"}`}
            style={{ fontSize: "0.75rem", padding: "0.35rem 0.75rem" }}
          >
            {st} ({st === "ALL" ? alerts.length : alerts.filter(a => a.severity === st).length})
          </button>
        ))}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
        {alerts.length === 0 ? (
          <div className="card" style={{ textAlign: "center", padding: "3rem", color: "var(--text-muted)" }}>
            No active alerts.
          </div>
        ) : filteredAlerts.length === 0 ? (
          <div className="card" style={{ textAlign: "center", padding: "3rem", color: "var(--text-muted)" }}>
            No alerts matching current filter.
          </div>
        ) : (
          filteredAlerts.map(al => (
            <div
              key={al.alert_id}
              className="card"
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                opacity: al.is_read ? 0.7 : 1,
                borderLeft: `4px solid ${
                  al.severity === "CRITICAL" ? "#ef4444" :
                  al.severity === "WARNING" ? "#f59e0b" : "#3b82f6"
                }`
              }}
            >
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.25rem" }}>
                  <span className={`badge ${
                    al.severity === "CRITICAL" ? "badge-critical" :
                    al.severity === "WARNING" ? "badge-warning" : "badge-info"
                  }`}>
                    {al.severity}
                  </span>
                  <strong style={{ fontSize: "0.9rem" }}>{al.title}</strong>
                  {al.is_read && <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>(Read)</span>}
                </div>
                <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", margin: 0 }}>
                  {al.message}
                </p>
                <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: "0.35rem", fontFamily: "var(--font-mono)" }}>
                  {new Date(al.timestamp).toLocaleString()} &bull; Entity: {al.related_entity_type} ({al.related_entity_id})
                </div>
              </div>

              <div style={{ display: "flex", gap: "0.5rem" }}>
                {!al.is_read && (
                  <button
                    className="btn btn-secondary"
                    style={{ fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}
                    onClick={() => handleMarkRead(al.alert_id)}
                  >
                    <Check size={13} /> Mark Read
                  </button>
                )}
                {al.action_url && (
                  <button
                    className="btn btn-primary"
                    style={{ fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}
                    onClick={() => navigate(al.action_url)}
                  >
                    Inspect
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
