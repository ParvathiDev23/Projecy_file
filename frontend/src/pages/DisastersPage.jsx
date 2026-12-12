import React, { useState, useEffect } from "react";
import { Flame, Plus, Trash2, Edit2, ShieldAlert, AlertTriangle, X } from "lucide-react";
import { api } from "../services/api";

export default function DisastersPage() {
  const [disasters, setDisasters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [formData, setFormData] = useState({
    disaster_type: "Flood",
    location_name: "",
    latitude: 11.0168,
    longitude: 76.9558,
    severity: "CRITICAL",
    priority: "CRITICAL",
    description: "",
    status: "ACTIVE",
    required_supplies: [
      { type: "Water", quantity: 300, unit: "litres" },
      { type: "Food", quantity: 200, unit: "packs" },
      { type: "Medicine", quantity: 50, unit: "kits" }
    ]
  });

  useEffect(() => {
    loadDisasters();
  }, []);

  const loadDisasters = async () => {
    try {
      const res = await api.getDisasters();
      setDisasters(res.data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createDisaster(formData);
      setShowModal(false);
      loadDisasters();
    } catch (err) {
      alert("Error creating disaster event");
    }
  };

  const handleDelete = async (id) => {
    if (window.confirm(`Archive disaster event ${id}?`)) {
      await api.deleteDisaster(id);
      loadDisasters();
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Flame size={22} color="#ef4444" /> Disaster Events Management
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Incident Command System &bull; Register, monitor, and coordinate disaster zones
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={16} /> Register New Disaster
        </button>
      </div>

      {/* Disasters Table */}
      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Category</th>
              <th>Location</th>
              <th>Severity</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Associated Hazards</th>
              <th>Missions</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {disasters.length === 0 ? (
              <tr>
                <td colSpan={9} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No disasters registered yet.
                </td>
              </tr>
            ) : (
              disasters.map((d) => (
              <tr key={d.id}>
                <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "#60a5fa" }}>{d.id}</td>
                <td><strong>{d.disaster_type}</strong></td>
                <td>{d.location_name}</td>
                <td>
                  <span className={`badge ${d.severity === "CRITICAL" ? "badge-critical" : d.severity === "HIGH" ? "badge-warning" : "badge-safe"}`}>
                    {d.severity}
                  </span>
                </td>
                <td>
                  <span className={`badge ${d.priority === "CRITICAL" ? "badge-critical" : "badge-info"}`}>
                    {d.priority}
                  </span>
                </td>
                <td>
                  <span className="badge badge-neutral">{d.status}</span>
                </td>
                <td>{d.hazard_count || 0} Events</td>
                <td>{d.mission_count || 0} Active</td>
                <td>
                  <button className="btn btn-danger" style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }} onClick={() => handleDelete(d.id)}>
                    <Trash2 size={13} />
                  </button>
                </td>
              </tr>
            ))
            )}
          </tbody>
        </table>
      </div>

      {/* Register Modal */}
      {showModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700 }}>Register New Disaster Event</h3>
              <button onClick={() => setShowModal(false)}><X size={20} color="var(--text-muted)" /></button>
            </div>
            <form onSubmit={handleCreate}>
              <div className="form-group">
                <label className="form-label">Disaster Category</label>
                <select className="form-select" value={formData.disaster_type} onChange={e => setFormData({ ...formData, disaster_type: e.target.value })}>
                  <option value="Flood">Flood</option>
                  <option value="Cyclone">Cyclone</option>
                  <option value="Earthquake">Earthquake</option>
                  <option value="Landslide">Landslide</option>
                  <option value="Structural Failure">Structural Failure</option>
                  <option value="Other">Other</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Location Name</label>
                <input required className="form-input" placeholder="e.g. Noyyal River Embankment" value={formData.location_name} onChange={e => setFormData({ ...formData, location_name: e.target.value })} />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                <div className="form-group">
                  <label className="form-label">Latitude</label>
                  <input type="number" step="0.0001" className="form-input" value={formData.latitude} onChange={e => setFormData({ ...formData, latitude: parseFloat(e.target.value) })} />
                </div>
                <div className="form-group">
                  <label className="form-label">Longitude</label>
                  <input type="number" step="0.0001" className="form-input" value={formData.longitude} onChange={e => setFormData({ ...formData, longitude: parseFloat(e.target.value) })} />
                </div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                <div className="form-group">
                  <label className="form-label">Severity</label>
                  <select className="form-select" value={formData.severity} onChange={e => setFormData({ ...formData, severity: e.target.value })}>
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Priority</label>
                  <select className="form-select" value={formData.priority} onChange={e => setFormData({ ...formData, priority: e.target.value })}>
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Operational Description</label>
                <textarea rows={3} className="form-textarea" placeholder="Detail observed ground impact..." value={formData.description} onChange={e => setFormData({ ...formData, description: e.target.value })} />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Register Disaster</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
