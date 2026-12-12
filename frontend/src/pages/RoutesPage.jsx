import React, { useState, useEffect } from "react";
import { Route, Play, RotateCcw, ShieldCheck, AlertTriangle, ArrowRight, CheckCircle } from "lucide-react";
import { api } from "../services/api";
import DisasterMap from "../components/DisasterMap";

export default function RoutesPage() {
  const [routes, setRoutes] = useState([]);
  const [roads, setRoads] = useState([]);
  const [missions, setMissions] = useState([]);
  const [selectedRoute, setSelectedRoute] = useState(null);
  const [rerouteResult, setRerouteResult] = useState(null);

  const [form, setForm] = useState({
    origin_name: "",
    origin_lat: 11.0168,
    origin_lng: 76.9558,
    destination_name: "",
    destination_lat: 10.9850,
    destination_lng: 76.9800,
    route_type: "RISK_AWARE",
    w_distance: 1.0,
    w_time: 1.5,
    w_risk: 8.0
  });

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [rRes, roadRes, mRes] = await Promise.all([
        api.getRoutes(),
        api.getRoads(),
        api.getMissions()
      ]);
      setRoutes(rRes.data);
      setRoads(roadRes.data);
      setMissions(mRes.data);
      if (rRes.data.length > 0 && !selectedRoute) {
        setSelectedRoute(rRes.data[0]);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!form.origin_name || !form.destination_name) {
      alert("Please enter both origin and destination locations.");
      return;
    }
    try {
      const res = await api.generateRoute(form);
      loadData();
      setSelectedRoute(res.data);
      alert(`Route ${res.data.route_id} generated! Distance: ${res.data.total_distance_km}km, ETA: ${res.data.estimated_time_min}min`);
    } catch (e) {
      alert("Error generating route: " + (e.response?.data?.detail || e.message));
    }
  };

  const handleSimulateBlockage = async (segmentId) => {
    try {
      const res = await api.updateRoadStatus(segmentId, {
        availability: "BLOCKED",
        reason: "Simulated road hazard event",
        trigger_reroute: true
      });
      loadData();
      if (res.data.dynamic_reroutes_triggered > 0) {
        setRerouteResult(res.data.reroute_details[0]);
      } else {
        alert(`Road ${segmentId} marked BLOCKED. No active traversing missions were affected.`);
      }
    } catch (e) {
      alert("Error blocking road");
    }
  };

  const handleUnblock = async (segmentId) => {
    try {
      await api.updateRoadStatus(segmentId, {
        availability: "OPEN",
        reason: "Road cleared by emergency crew",
        trigger_reroute: true
      });
      loadData();
      alert(`Road ${segmentId} restored to OPEN.`);
    } catch (e) {
      alert("Error restoring road");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div>
        <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Route size={22} color="#06b6d4" /> Hazard-Aware Routing & Dynamic Re-routing Engine
        </h1>
      </div>

      {/* Dynamic Re-Routing Notification Banner */}
      {rerouteResult && (
        <div style={{ background: "rgba(239, 68, 68, 0.15)", border: "1px solid #ef4444", borderRadius: "0.5rem", padding: "1rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <span className="badge badge-critical">ROUTE UPDATED</span>
              <strong style={{ color: "#fca5a5", fontSize: "0.95rem" }}>
                Dynamic Re-routing Triggered for Mission {rerouteResult.mission_id}
              </strong>
            </div>
            <button className="btn btn-secondary" style={{ fontSize: "0.75rem", padding: "0.2rem 0.5rem" }} onClick={() => setRerouteResult(null)}>
              Dismiss
            </button>
          </div>

          <div style={{ fontSize: "0.875rem", marginBottom: "0.75rem", color: "var(--text-primary)" }}>
            <strong>Reason for Change: </strong>
            <span style={{ color: "#f87171" }}>{rerouteResult.reason_for_change}</span>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: "0.75rem", fontSize: "0.8125rem" }}>
            <div style={{ background: "var(--bg-surface)", padding: "0.5rem", borderRadius: "0.375rem" }}>
              <div style={{ color: "var(--text-muted)" }}>Old ETA &rarr; New ETA</div>
              <strong style={{ fontSize: "1rem" }}>{rerouteResult.previous_eta_min}m &rarr; {rerouteResult.new_eta_min}m</strong>
              <div style={{ color: rerouteResult.time_delta_min > 0 ? "#f87171" : "#34d399", fontSize: "0.75rem" }}>
                Diff: {rerouteResult.time_delta_min > 0 ? `+${rerouteResult.time_delta_min}` : rerouteResult.time_delta_min} min
              </div>
            </div>

            <div style={{ background: "var(--bg-surface)", padding: "0.5rem", borderRadius: "0.375rem" }}>
              <div style={{ color: "var(--text-muted)" }}>Old Dist &rarr; New Dist</div>
              <strong style={{ fontSize: "1rem" }}>{rerouteResult.previous_distance_km}km &rarr; {rerouteResult.new_distance_km}km</strong>
              <div style={{ color: "var(--text-secondary)", fontSize: "0.75rem" }}>
                Diff: {rerouteResult.distance_delta_km > 0 ? `+${rerouteResult.distance_delta_km}` : rerouteResult.distance_delta_km} km
              </div>
            </div>

            <div style={{ background: "var(--bg-surface)", padding: "0.5rem", borderRadius: "0.375rem" }}>
              <div style={{ color: "var(--text-muted)" }}>Risk Delta</div>
              <strong style={{ fontSize: "1rem" }}>{rerouteResult.risk_delta}</strong>
              <div style={{ color: "#34d399", fontSize: "0.75rem" }}>Safety Validated</div>
            </div>
          </div>
        </div>
      )}

      {/* Main Grid: Generator & Network Segment Controller Left, Map Right */}
      <div style={{ display: "grid", gridTemplateColumns: "1.2fr 1.8fr", gap: "1.5rem" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          {/* Route Generator Form */}
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.75rem" }}>
              Calculate Hazard-Aware Path
            </h3>
            <form onSubmit={handleGenerate}>
              <div className="form-group">
                <label className="form-label">Algorithm Routing Mode</label>
                <select className="form-select" value={form.route_type} onChange={e => setForm({ ...form, route_type: e.target.value })}>
                  <option value="RISK_AWARE">Risk-Aware Dijkstra (Distance + Time + Risk Cost)</option>
                  <option value="SHORTEST_PATH_BASELINE">Shortest-Path Baseline (Ignores Hazard Risk until Closed)</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Origin Location</label>
                <input required className="form-input" placeholder="e.g. Central Logistics Hub" value={form.origin_name} onChange={e => setForm({ ...form, origin_name: e.target.value })} />
              </div>

              <div className="form-group">
                <label className="form-label">Destination Location</label>
                <input required className="form-input" placeholder="e.g. Relief Camp Sector 4" value={form.destination_name} onChange={e => setForm({ ...form, destination_name: e.target.value })} />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "0.5rem", marginTop: "0.5rem" }}>
                <div>
                  <label className="form-label">w_dist</label>
                  <input type="number" step="0.5" className="form-input" value={form.w_distance} onChange={e => setForm({ ...form, w_distance: parseFloat(e.target.value) })} />
                </div>
                <div>
                  <label className="form-label">w_time</label>
                  <input type="number" step="0.5" className="form-input" value={form.w_time} onChange={e => setForm({ ...form, w_time: parseFloat(e.target.value) })} />
                </div>
                <div>
                  <label className="form-label">w_risk</label>
                  <input type="number" step="1.0" className="form-input" value={form.w_risk} onChange={e => setForm({ ...form, w_risk: parseFloat(e.target.value) })} />
                </div>
              </div>

              <button type="submit" className="btn btn-primary" style={{ width: "100%", marginTop: "1rem" }}>
                <Play size={14} /> Generate Route
              </button>
            </form>
          </div>

          {/* Interactive Road Network Controller */}
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.5rem" }}>
              Network Passability Controller ({roads.length})
            </h3>
            <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginBottom: "0.75rem" }}>
              Toggle segments to BLOCKED to test instantaneous route invalidation and dynamic re-routing:
            </p>
            {roads.length === 0 ? (
              <div style={{ color: "var(--text-muted)", fontSize: "0.8rem", textAlign: "center", padding: "1rem" }}>
                No road segments registered.
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", maxHeight: "220px", overflowY: "auto" }}>
                {roads.map(r => (
                  <div
                    key={r.segment_id}
                    style={{
                      background: "var(--bg-surface-elevated)",
                      border: "1px solid var(--border-subtle)",
                      borderRadius: "0.375rem",
                      padding: "0.4rem 0.6rem",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      fontSize: "0.8rem"
                    }}
                  >
                    <div>
                      <strong style={{ color: r.availability === "BLOCKED" ? "#f87171" : r.availability === "RISKY" ? "#fbbf24" : "#34d399" }}>
                        {r.segment_id}
                      </strong>: {r.name}
                      <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
                        Risk: {r.risk_score} | {r.distance_km}km
                      </div>
                    </div>
                    {r.availability !== "BLOCKED" ? (
                      <button
                        className="btn btn-danger"
                        style={{ fontSize: "0.7rem", padding: "0.2rem 0.5rem" }}
                        onClick={() => handleSimulateBlockage(r.segment_id)}
                      >
                        Block Road
                      </button>
                    ) : (
                      <button
                        className="btn btn-success"
                        style={{ fontSize: "0.7rem", padding: "0.2rem 0.5rem" }}
                        onClick={() => handleUnblock(r.segment_id)}
                      >
                        Restore Open
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Active Map & Generated Routes */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div className="card" style={{ height: "400px", padding: "0.75rem", display: "flex", flexDirection: "column" }}>
            <div className="card-header" style={{ marginBottom: "0.5rem" }}>
              <div className="card-title">
                <Route size={16} color="#06b6d4" />
                Network Route & Blocked Segment Map
              </div>
            </div>
            <div style={{ flex: 1, minHeight: 0 }}>
              <DisasterMap
                roads={roads}
                activeRoutes={routes.filter(r => r.status === "ACTIVE" || r.status === "INVALIDATED")}
              />
            </div>
          </div>

          {/* Generated Routes List (Requirement 6 & 9) */}
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.5rem" }}>
              Active Route Plans ({routes.length})
            </h3>
            {routes.length === 0 ? (
              <div style={{ color: "var(--text-muted)", fontSize: "0.85rem", textAlign: "center", padding: "1.5rem" }}>
                No routes generated.
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem", maxHeight: "180px", overflowY: "auto" }}>
                {routes.map(rt => (
                  <div
                    key={rt.route_id}
                    style={{
                      background: "var(--bg-surface-elevated)",
                      border: "1px solid var(--border-subtle)",
                      borderRadius: "0.375rem",
                      padding: "0.5rem 0.75rem",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      fontSize: "0.8rem"
                    }}
                  >
                    <div>
                      <span style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: rt.status === "ACTIVE" ? "#34d399" : "#f87171" }}>
                        {rt.route_id}
                      </span>
                      <span style={{ marginLeft: "0.5rem", color: "var(--text-muted)" }}>({rt.route_type})</span>
                      <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                        Dist: {rt.total_distance_km} km | ETA: {rt.estimated_time_min} min | Risk: {rt.total_risk_score}
                      </div>
                    </div>
                    <span className={`badge ${rt.status === "ACTIVE" ? "badge-safe" : "badge-critical"}`}>
                      {rt.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
