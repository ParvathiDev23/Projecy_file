import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShieldAlert, Plus, Play, Pause, CheckCircle, RotateCcw, X, ExternalLink } from "lucide-react";
import { api } from "../services/api";

export default function MissionsPage() {
  const [missions, setMissions] = useState([]);
  const [disasters, setDisasters] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [volunteers, setVolunteers] = useState([]);
  const [supplies, setSupplies] = useState([]);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showAssignModal, setShowAssignModal] = useState(null);
  const navigate = useNavigate();

  const [createForm, setCreateForm] = useState({
    disaster_id: "",
    title: "",
    destination_name: "",
    destination_lat: 10.9850,
    destination_lng: 76.9800,
    pickup_point_name: "",
    pickup_lat: 11.0168,
    pickup_lng: 76.9558,
    priority: "HIGH",
    requested_supplies: []
  });

  const [assignForm, setAssignForm] = useState({
    assigned_vehicle_id: "",
    assigned_volunteers: []
  });

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [mRes, dRes, vRes, volRes, supRes] = await Promise.all([
        api.getMissions(),
        api.getDisasters(),
        api.getVehicles(),
        api.getVolunteers(),
        api.getSupplies()
      ]);
      setMissions(mRes.data);
      setDisasters(dRes.data);
      setVehicles(vRes.data);
      setVolunteers(volRes.data);
      setSupplies(supRes.data);
      if (dRes.data.length > 0 && !createForm.disaster_id) {
        setCreateForm(prev => ({ ...prev, disaster_id: dRes.data[0].id }));
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleCreateMission = async (e) => {
    e.preventDefault();
    try {
      await api.createMission(createForm);
      setShowCreateModal(false);
      loadData();
    } catch (err) {
      alert("Error creating relief mission");
    }
  };

  const handleAssign = async (e) => {
    e.preventDefault();
    if (!showAssignModal) return;
    try {
      const res = await api.assignMission(showAssignModal.mission_id, {
        ...assignForm,
        generate_route: true
      });
      setShowAssignModal(null);
      loadData();
      if (!res.data.safety_validation?.valid) {
        alert("Warning: Safety Engine noted violations: " + res.data.safety_validation.violations.join("; "));
      } else {
        alert("Mission assigned and hazard-aware route calculated successfully!");
      }
    } catch (err) {
      alert("Error assigning mission resources");
    }
  };

  const handleStatusChange = async (missionId, status) => {
    try {
      await api.updateMission(missionId, { status });
      loadData();
    } catch (e) {
      alert("Error updating status");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <ShieldAlert size={22} color="#3b82f6" /> Relief Missions Command
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Tactical Operations &bull; Dispatching cargo, field teams, and hazard-aware routes
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
          <Plus size={16} /> Create Relief Mission
        </button>
      </div>

      {/* Missions Table */}
      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Mission ID</th>
              <th>Title</th>
              <th>Destination</th>
              <th>Priority</th>
              <th>Assigned Vehicle</th>
              <th>Volunteers</th>
              <th>Status</th>
              <th>Route Status</th>
              <th>Operations</th>
            </tr>
          </thead>
          <tbody>
            {missions.length === 0 ? (
              <tr>
                <td colSpan={9} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No active missions.
                </td>
              </tr>
            ) : (
              missions.map((m) => (
              <tr key={m.mission_id}>
                <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "#60a5fa" }}>
                  <Link to={`/missions/${m.mission_id}`} style={{ textDecoration: "underline" }}>
                    {m.mission_id}
                  </Link>
                </td>
                <td><strong>{m.title}</strong></td>
                <td>{m.destination_name}</td>
                <td>
                  <span className={`badge ${m.priority === "CRITICAL" ? "badge-critical" : "badge-info"}`}>
                    {m.priority}
                  </span>
                </td>
                <td>{m.assigned_vehicle_id || <span style={{ color: "var(--text-muted)" }}>Unassigned</span>}</td>
                <td>{m.assigned_volunteers?.length || 0} Assigned</td>
                <td>
                  <span className={`badge ${
                    m.status === "COMPLETED" ? "badge-safe" :
                    m.status === "IN_PROGRESS" ? "badge-info" :
                    m.status === "REASSIGNED" ? "badge-warning" : "badge-neutral"
                  }`}>
                    {m.status}
                  </span>
                </td>
                <td>
                  {m.route ? (
                    <span style={{ fontSize: "0.75rem", color: m.route.status === "ACTIVE" ? "#34d399" : "#f87171" }}>
                      {m.route.status} ({m.route.total_distance_km}km, {m.route.estimated_time_min}m)
                    </span>
                  ) : (
                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>No Route</span>
                  )}
                </td>
                <td>
                  <div style={{ display: "flex", gap: "0.4rem" }}>
                    {m.status === "PENDING" && (
                      <button
                        className="btn btn-primary"
                        style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }}
                        onClick={() => {
                          setShowAssignModal(m);
                          setAssignForm({
                            assigned_vehicle_id: vehicles[0]?.vehicle_id || "",
                            assigned_volunteers: volunteers.slice(0, 2).map(v => v.volunteer_id)
                          });
                        }}
                      >
                        Assign
                      </button>
                    )}
                    {m.status === "ASSIGNED" && (
                      <button
                        className="btn btn-success"
                        style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }}
                        onClick={() => handleStatusChange(m.mission_id, "IN_PROGRESS")}
                      >
                        <Play size={12} /> Start
                      </button>
                    )}
                    {m.status === "IN_PROGRESS" && (
                      <button
                        className="btn btn-success"
                        style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }}
                        onClick={() => api.completeMission(m.mission_id).then(loadData)}
                      >
                        <CheckCircle size={12} /> Complete
                      </button>
                    )}
                    <Link
                      to={`/missions/${m.mission_id}`}
                      className="btn btn-secondary"
                      style={{ fontSize: "0.75rem", padding: "0.25rem 0.5rem" }}
                    >
                      <ExternalLink size={12} /> View
                    </Link>
                  </div>
                </td>
              </tr>
            ))
            )}
          </tbody>
        </table>
      </div>

      {/* Create Mission Modal */}
      {showCreateModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700 }}>Deploy New Relief Mission</h3>
              <button onClick={() => setShowCreateModal(false)}><X size={20} color="var(--text-muted)" /></button>
            </div>
            <form onSubmit={handleCreateMission}>
              <div className="form-group">
                <label className="form-label">Related Disaster Event</label>
                <select className="form-select" value={createForm.disaster_id} onChange={e => setCreateForm({ ...createForm, disaster_id: e.target.value })}>
                  {disasters.map(d => (
                    <option key={d.id} value={d.id}>{d.id} - {d.location_name} ({d.disaster_type})</option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Mission Title</label>
                <input required className="form-input" placeholder="e.g. Flood Triage & Emergency Water Supply" value={createForm.title} onChange={e => setCreateForm({ ...createForm, title: e.target.value })} />
              </div>

              <div className="form-group">
                <label className="form-label">Destination Location Name</label>
                <input required className="form-input" placeholder="e.g. Singanallur Relief Camp" value={createForm.destination_name} onChange={e => setCreateForm({ ...createForm, destination_name: e.target.value })} />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                <div className="form-group">
                  <label className="form-label">Destination Latitude</label>
                  <input type="number" step="0.0001" className="form-input" value={createForm.destination_lat} onChange={e => setCreateForm({ ...createForm, destination_lat: parseFloat(e.target.value) })} />
                </div>
                <div className="form-group">
                  <label className="form-label">Destination Longitude</label>
                  <input type="number" step="0.0001" className="form-input" value={createForm.destination_lng} onChange={e => setCreateForm({ ...createForm, destination_lng: parseFloat(e.target.value) })} />
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Priority</label>
                <select className="form-select" value={createForm.priority} onChange={e => setCreateForm({ ...createForm, priority: e.target.value })}>
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowCreateModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Create Mission</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Assign Modal */}
      {showAssignModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h3 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: "1rem" }}>
              Assign Resources: {showAssignModal.title}
            </h3>
            <form onSubmit={handleAssign}>
              <div className="form-group">
                <label className="form-label">Assign Vehicle</label>
                <select
                  className="form-select"
                  value={assignForm.assigned_vehicle_id}
                  onChange={e => setAssignForm({ ...assignForm, assigned_vehicle_id: e.target.value })}
                >
                  <option value="">-- Select Available Vehicle --</option>
                  {vehicles.map(v => (
                    <option key={v.vehicle_id} value={v.vehicle_id}>
                      {v.vehicle_name} ({v.vehicle_type}, {v.capacity_tonnes}t capacity, {v.availability})
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Assign Volunteer Personnel</label>
                <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", maxHeight: "150px", overflowY: "auto" }}>
                  {volunteers.map(vol => (
                    <label key={vol.volunteer_id} style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.85rem", cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        checked={assignForm.assigned_volunteers.includes(vol.volunteer_id)}
                        onChange={e => {
                          if (e.target.checked) {
                            setAssignForm({ ...assignForm, assigned_volunteers: [...assignForm.assigned_volunteers, vol.volunteer_id] });
                          } else {
                            setAssignForm({ ...assignForm, assigned_volunteers: assignForm.assigned_volunteers.filter(id => id !== vol.volunteer_id) });
                          }
                        }}
                      />
                      {vol.name} &bull; {vol.skills?.join(", ") || "General"} ({vol.availability})
                    </label>
                  ))}
                </div>
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowAssignModal(null)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Authorize & Generate Route</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
