import React, { useState, useEffect } from "react";
import { AlertTriangle, CheckCircle, XCircle, ShieldCheck, Plus, Filter, X } from "lucide-react";
import { api } from "../services/api";

export default function HazardsPage() {
  const [hazards, setHazards] = useState([]);
  const [roads, setRoads] = useState([]);
  const [filterStatus, setFilterStatus] = useState("ALL");
  const [showConfirmModal, setShowConfirmModal] = useState(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [blockRoad, setBlockRoad] = useState(true);
  const [reviewNotes, setReviewNotes] = useState("");

  const [createForm, setCreateForm] = useState({
    hazard_type: "blocked_road",
    severity: "HIGH",
    confidence: 0.90,
    latitude: 11.0168,
    longitude: 76.9558,
    source: "Manual report",
    affected_road_segment_id: "",
    status: "UNCONFIRMED"
  });

  useEffect(() => {
    loadData();
    const onLive = () => loadData();
    window.addEventListener("disaster-live-update", onLive);
    return () => window.removeEventListener("disaster-live-update", onLive);
  }, []);

  const loadData = async () => {
    try {
      const [hRes, rRes] = await Promise.all([
        api.getHazards(),
        api.getRoads()
      ]);
      setHazards(hRes.data);
      setRoads(rRes.data);
      if (rRes.data.length > 0 && !createForm.affected_road_segment_id) {
        const r0 = rRes.data[0];
        setCreateForm(prev => ({
          ...prev,
          affected_road_segment_id: r0.segment_id,
          latitude: (r0.start_lat + r0.end_lat) / 2.0,
          longitude: (r0.start_lng + r0.end_lng) / 2.0,
        }));
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleConfirm = async () => {
    if (!showConfirmModal) return;
    try {
      const res = await api.confirmHazard(showConfirmModal.id, {
        action: "CONFIRM",
        review_notes: reviewNotes || "Confirmed by command centre operator",
        block_road: blockRoad,
        reviewer: "Command Centre Operator"
      });
      setShowConfirmModal(null);
      setReviewNotes("");
      loadData();
      if (res.data.dynamic_rerouting_triggered) {
        alert("Hazard confirmed! Dynamic Re-routing was triggered for affected active missions.");
      }
    } catch (e) {
      alert("Error confirming hazard");
    }
  };

  const handleReject = async (hazardId) => {
    const reason = prompt("Enter justification for rejecting hazard (false positive):", "Sensor / vision false positive");
    if (!reason) return;
    try {
      await api.rejectHazard(hazardId, { action: "REJECT", review_notes: reason });
      loadData();
    } catch (e) {
      alert("Error rejecting hazard");
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createHazard(createForm);
      setShowCreateModal(false);
      loadData();
    } catch (e) {
      alert("Error creating hazard");
    }
  };

  const filteredHazards = filterStatus === "ALL"
    ? hazards
    : hazards.filter(h => h.status === filterStatus);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <AlertTriangle size={22} color="#f59e0b" /> Hazard Event Management
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Visual Detections & Field Observations &bull; Human Authorization & Road Network Association
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
          <Plus size={16} /> Log Manual Hazard
        </button>
      </div>

      {/* Filter Tabs */}
      <div style={{ display: "flex", gap: "0.5rem", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
        {["ALL", "UNCONFIRMED", "CONFIRMED", "REJECTED"].map((st) => (
          <button
            key={st}
            onClick={() => setFilterStatus(st)}
            className={`btn ${filterStatus === st ? "btn-primary" : "btn-secondary"}`}
            style={{ fontSize: "0.75rem", padding: "0.35rem 0.75rem" }}
          >
            {st} ({st === "ALL" ? hazards.length : hazards.filter(h => h.status === st).length})
          </button>
        ))}
      </div>

      {/* Hazards Table */}
      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Hazard ID</th>
              <th>Type</th>
              <th>Severity</th>
              <th>Confidence</th>
              <th>Road Segment</th>
              <th>Source</th>
              <th>Status</th>
              <th>Reviewer</th>
              <th>Actions / Override</th>
            </tr>
          </thead>
          <tbody>
            {filteredHazards.length === 0 ? (
              <tr>
                <td colSpan={9} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No hazards detected.
                </td>
              </tr>
            ) : (
              filteredHazards.map((h) => (
              <tr key={h.id}>
                <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "#60a5fa" }}>{h.id}</td>
                <td>
                  <strong style={{ color: "#f8fafc" }}>{h.hazard_type.replace('_', ' ').toUpperCase()}</strong>
                </td>
                <td>
                  <span className={`badge ${h.severity === "CRITICAL" ? "badge-critical" : h.severity === "HIGH" ? "badge-warning" : "badge-safe"}`}>
                    {h.severity}
                  </span>
                </td>
                <td style={{ fontFamily: "var(--font-mono)" }}>{(h.confidence * 100).toFixed(1)}%</td>
                <td>
                  {h.affected_road_segment_id ? (
                    <span style={{ color: "#f87171", fontWeight: 600 }}>{h.affected_road_segment_id}</span>
                  ) : (
                    <span style={{ color: "var(--text-muted)" }}>None</span>
                  )}
                </td>
                <td><span className="badge badge-neutral">{h.source}</span></td>
                <td>
                  <span className={`badge ${h.status === "CONFIRMED" ? "badge-safe" : h.status === "REJECTED" ? "badge-critical" : "badge-warning"}`}>
                    {h.status}
                  </span>
                </td>
                <td style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                  {h.reviewed_by || "-"}
                </td>
                <td>
                  {h.status === "UNCONFIRMED" ? (
                    <div style={{ display: "flex", gap: "0.4rem" }}>
                      <button
                        className="btn btn-success"
                        style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }}
                        onClick={() => setShowConfirmModal(h)}
                      >
                        <CheckCircle size={13} /> Confirm
                      </button>
                      <button
                        className="btn btn-danger"
                        style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }}
                        onClick={() => handleReject(h.id)}
                      >
                        <XCircle size={13} /> Reject
                      </button>
                    </div>
                  ) : (
                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>Locked ({h.status})</span>
                  )}
                </td>
              </tr>
            ))
            )}
          </tbody>
        </table>
      </div>

      {/* Confirm Modal */}
      {showConfirmModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h3 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: "0.5rem" }}>
              Confirm Hazard {showConfirmModal.id}
            </h3>
            <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", marginBottom: "1rem" }}>
              Confirming this hazard will validate the incident. If associated with a road segment ({showConfirmModal.affected_road_segment_id || "None"}), the road will be immediately set to BLOCKED and all traversing active missions will be dynamically rerouted.
            </p>

            <div className="form-group">
              <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.875rem", cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={blockRoad}
                  onChange={e => setBlockRoad(e.target.checked)}
                />
                Mark Road Segment {showConfirmModal.affected_road_segment_id} as BLOCKED (Infinite cost in router)
              </label>
            </div>

            <div className="form-group">
              <label className="form-label">Operator Review Notes</label>
              <textarea
                rows={3}
                className="form-textarea"
                placeholder="Ground confirmation details..."
                value={reviewNotes}
                onChange={e => setReviewNotes(e.target.value)}
              />
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
              <button className="btn btn-secondary" onClick={() => setShowConfirmModal(null)}>Cancel</button>
              <button className="btn btn-success" onClick={handleConfirm}>Authorize Confirmation</button>
            </div>
          </div>
        </div>
      )}

      {/* Create Modal */}
      {showCreateModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700 }}>Log Hazard Observation</h3>
              <button onClick={() => setShowCreateModal(false)}><X size={20} color="var(--text-muted)" /></button>
            </div>
            <form onSubmit={handleCreate}>
              <div className="form-group">
                <label className="form-label">Hazard Class</label>
                <select className="form-select" value={createForm.hazard_type} onChange={e => setCreateForm({ ...createForm, hazard_type: e.target.value })}>
                  <option value="flood_water">flood_water</option>
                  <option value="blocked_road">blocked_road</option>
                  <option value="debris">debris</option>
                  <option value="damaged_structure">damaged_structure</option>
                  <option value="fallen_tree">fallen_tree</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Affected Road Segment</label>
                <select className="form-select" value={createForm.affected_road_segment_id} onChange={e => setCreateForm({ ...createForm, affected_road_segment_id: e.target.value })}>
                  {roads.map(r => (
                    <option key={r.segment_id} value={r.segment_id}>
                      {r.segment_id} - {r.name} ({r.availability})
                    </option>
                  ))}
                </select>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                <div className="form-group">
                  <label className="form-label">Severity</label>
                  <select className="form-select" value={createForm.severity} onChange={e => setCreateForm({ ...createForm, severity: e.target.value })}>
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Confidence</label>
                  <input type="number" step="0.05" min="0" max="1" className="form-input" value={createForm.confidence} onChange={e => setCreateForm({ ...createForm, confidence: parseFloat(e.target.value) })} />
                </div>
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowCreateModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Log Hazard</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
