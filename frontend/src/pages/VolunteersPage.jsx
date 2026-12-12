import React, { useState, useEffect } from "react";
import { Users, Plus, Phone, CheckCircle, Clock, Shield, X } from "lucide-react";
import { api } from "../services/api";

export default function VolunteersPage() {
  const [volunteers, setVolunteers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    name: "",
    phone: "",
    skills: ["First Aid"],
    current_location: "",
    availability: "AVAILABLE"
  });

  useEffect(() => {
    loadVolunteers();
  }, []);

  const loadVolunteers = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getVolunteers();
      setVolunteers(res.data);
    } catch (e) {
      console.error(e);
      setError("Unable to load volunteers. Retry.");
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createVolunteer(form);
      setShowModal(false);
      setForm({ name: "", phone: "", skills: ["First Aid"], current_location: "", availability: "AVAILABLE" });
      loadVolunteers();
    } catch (e) {
      alert("Error adding volunteer");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Users size={22} color="#06b6d4" /> Field Volunteer Force Management
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Roster &bull; Skill sets, geographic location, and operational availability
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={16} /> Register Volunteer
        </button>
      </div>

      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Contact Phone</th>
              <th>Certified Skills</th>
              <th>Current Station</th>
              <th>Availability</th>
              <th>Current Mission</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  Loading volunteers...
                </td>
              </tr>
            ) : error ? (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "2.5rem", color: "#f87171" }}>
                  {error} <button className="btn btn-secondary" style={{ marginLeft: "0.5rem" }} onClick={loadVolunteers}>Retry</button>
                </td>
              </tr>
            ) : volunteers.length === 0 ? (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No volunteers registered.
                </td>
              </tr>
            ) : (
              volunteers.map(v => (
                <tr key={v.volunteer_id}>
                  <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "#60a5fa" }}>{v.volunteer_id}</td>
                  <td><strong>{v.name}</strong></td>
                  <td>{v.phone || "-"}</td>
                  <td>
                    <div style={{ display: "flex", gap: "0.25rem", flexWrap: "wrap" }}>
                      {v.skills?.map((sk, idx) => (
                        <span key={idx} className="badge badge-neutral" style={{ fontSize: "0.65rem" }}>{sk}</span>
                      ))}
                    </div>
                  </td>
                  <td>{v.current_location || "Unassigned"}</td>
                  <td>
                    <span className={`badge ${
                      v.availability === "AVAILABLE" ? "badge-safe" :
                      v.availability === "ASSIGNED" ? "badge-info" :
                      v.availability === "BUSY" ? "badge-warning" : "badge-neutral"
                    }`}>
                      {v.availability}
                    </span>
                  </td>
                  <td style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                    {v.current_mission_id || "None"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {showModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700 }}>Register Field Volunteer</h3>
              <button onClick={() => setShowModal(false)}><X size={20} color="var(--text-muted)" /></button>
            </div>
            <form onSubmit={handleCreate}>
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input required className="form-input" placeholder="e.g. John Doe" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Phone Contact</label>
                <input required className="form-input" placeholder="e.g. +91 98765 43210" value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Base Location</label>
                <input className="form-input" placeholder="e.g. Central Logistics Hub" value={form.current_location} onChange={e => setForm({ ...form, current_location: e.target.value })} />
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Add Personnel</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
