import React, { useState, useEffect } from "react";
import { Bot, Play, ShieldCheck, Award, Users, Truck, AlertCircle } from "lucide-react";
import { api } from "../services/api";

export default function CoordinationPage() {
  const [status, setStatus] = useState(null);
  const [missions, setMissions] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [volunteers, setVolunteers] = useState([]);
  const [selectedMissionId, setSelectedMissionId] = useState("");
  const [recommendation, setRecommendation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [applying, setApplying] = useState(false);
  const [weights, setWeights] = useState({
    w_time: 1.0,
    w_safety: 2.5,
    w_utilization: 1.5,
    w_completion: 4.0
  });

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [stRes, mRes, vRes, volRes] = await Promise.all([
        api.getCoordinationStatus(),
        api.getMissions(),
        api.getVehicles(),
        api.getVolunteers()
      ]);
      setStatus(stRes.data);
      const pendingM = mRes.data.filter(m => m.status === "PENDING" || m.status === "REASSIGNED");
      setMissions(pendingM);
      setVehicles(vRes.data);
      setVolunteers(volRes.data);
      if (pendingM.length > 0 && !selectedMissionId) {
        setSelectedMissionId(pendingM[0].mission_id);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const handleGetRecommendation = async () => {
    if (!selectedMissionId) {
      alert("Please select a pending relief mission for cooperative MARL resource coordination.");
      return;
    }
    setCalculating(true);
    try {
      const res = await api.getCoordinationRecommendation(selectedMissionId, weights);
      setRecommendation(res.data);
    } catch (e) {
      alert("Error: " + (e.response?.data?.detail || "No coordination task available."));
    } finally {
      setCalculating(false);
    }
  };

  const handleApplyRecommendation = async () => {
    if (!recommendation || !selectedMissionId) return;
    setApplying(true);
    try {
      const res = await api.assignMission(selectedMissionId, {
        assigned_vehicle_id: recommendation.selected_vehicle_id,
        assigned_volunteers: recommendation.selected_volunteer_ids || [],
        generate_route: true
      });
      await loadData();
      setRecommendation(null);
      if (res.data?.safety_validation?.valid === false) {
        alert("Safety Engine flagged violations: " + res.data.safety_validation.violations.join("; "));
      } else {
        alert(`Dispatched ${recommendation.selected_vehicle_name || recommendation.selected_vehicle_id} and safe route generated!`);
      }
    } catch (e) {
      alert("Error applying MARL recommendation: " + (e.response?.data?.detail || e.message));
    } finally {
      setApplying(false);
    }
  };

  const hasTasks = status?.coordination_available && missions.length > 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div>
        <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Bot size={22} color="#8b5cf6" /> AI Resource Coordination & MARL Engine
        </h1>
        <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          Ray RLlib MultiAgentEnv Formulation &bull; Joint Vehicle Dispatch & Volunteer Team Pairing &bull; Cooperative Reward Optimization
        </p>
      </div>

      {/* Mathematical Reward Formulation Banner (IEEE III-E) */}
      <div className="card" style={{ background: "rgba(139, 92, 246, 0.08)", border: "1px solid rgba(139, 92, 246, 0.3)" }}>
        <div>
          <span style={{ fontSize: "0.75rem", color: "#c4b5fd", fontWeight: 600 }}>COOPERATIVE REWARD FUNCTION</span>
          <div style={{ fontFamily: "var(--font-mono)", fontSize: "1.05rem", fontWeight: 700, color: "#f8fafc", margin: "0.25rem 0" }}>
            R = w_time &times; R_time + w_safety &times; R_safety + w_util &times; R_util + w_comp &times; R_completion
          </div>
          <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            Deterministic Safety Constraints: Action masking rejects traversal of closed roads and prevents unsafe resource assignments.
          </div>
        </div>
      </div>

      {!hasTasks ? (
        /* Requirement 14: When no mission/resource data exists show "No coordination task available." */
        <div className="card" style={{ textAlign: "center", padding: "3.5rem 1.5rem", display: "flex", flexDirection: "column", alignItems: "center", gap: "1rem" }}>
          <AlertCircle size={40} color="#94a3b8" />
          <h2 style={{ fontSize: "1.15rem", fontWeight: 700, color: "var(--text-primary)" }}>
            No coordination task available.
          </h2>
          <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", maxWidth: "500px" }}>
            The Multi-Agent Reinforcement Learning coordination engine activates only when there are real operational missions, available vehicles, and volunteer units registered in the system.
          </p>
          <div style={{ display: "flex", gap: "1rem", marginTop: "0.5rem", fontSize: "0.8rem", color: "var(--text-muted)" }}>
            <span>Pending Missions: <strong>{missions.length}</strong></span>
            <span>&bull;</span>
            <span>Available Vehicles: <strong>{vehicles.filter(v => v.availability === "AVAILABLE").length}</strong></span>
            <span>&bull;</span>
            <span>Available Volunteers: <strong>{volunteers.filter(v => v.availability === "AVAILABLE").length}</strong></span>
          </div>
        </div>
      ) : (
        /* Main Grid: Policy Optimization Form Left, Multi-Agent State Right */
        <div style={{ display: "grid", gridTemplateColumns: "1.1fr 1.9fr", gap: "1.5rem" }}>
          {/* Left Column: MARL Optimization Controller */}
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div className="card">
              <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.75rem" }}>
                Policy Dispatch Recommendation
              </h3>

              <div className="form-group">
                <label className="form-label">Target Relief Mission</label>
                <select
                  className="form-select"
                  value={selectedMissionId}
                  onChange={e => setSelectedMissionId(e.target.value)}
                >
                  {missions.map(m => (
                    <option key={m.mission_id} value={m.mission_id}>
                      {m.mission_id} - {m.title} ({m.priority})
                    </option>
                  ))}
                </select>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginBottom: "1rem" }}>
                <div>
                  <label className="form-label">w_time</label>
                  <input type="number" step="0.5" className="form-input" value={weights.w_time} onChange={e => setWeights({ ...weights, w_time: parseFloat(e.target.value) })} />
                </div>
                <div>
                  <label className="form-label">w_safety</label>
                  <input type="number" step="0.5" className="form-input" value={weights.w_safety} onChange={e => setWeights({ ...weights, w_safety: parseFloat(e.target.value) })} />
                </div>
                <div>
                  <label className="form-label">w_utilization</label>
                  <input type="number" step="0.5" className="form-input" value={weights.w_utilization} onChange={e => setWeights({ ...weights, w_utilization: parseFloat(e.target.value) })} />
                </div>
                <div>
                  <label className="form-label">w_completion</label>
                  <input type="number" step="0.5" className="form-input" value={weights.w_completion} onChange={e => setWeights({ ...weights, w_completion: parseFloat(e.target.value) })} />
                </div>
              </div>

              <button
                className="btn btn-primary"
                style={{ width: "100%" }}
                onClick={handleGetRecommendation}
                disabled={calculating}
              >
                {calculating ? "Computing MARL Optimization..." : "Compute Cooperative Assignment"}
              </button>
            </div>

            {/* Recommendation Output */}
            {recommendation && (
              <div className="card" style={{ borderLeft: "3px solid #8b5cf6" }}>
                <div className="card-header">
                  <span className="badge badge-info">{recommendation.policy_type}</span>
                  <span style={{ fontFamily: "var(--font-mono)", fontWeight: 700, color: "#a78bfa" }}>
                    R_tot = {recommendation.total_reward}
                  </span>
                </div>
                <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", marginBottom: "0.75rem" }}>
                  {recommendation.explanation}
                </p>
                <div style={{ fontSize: "0.8rem", display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                  <div><strong>Selected Vehicle: </strong>{recommendation.selected_vehicle_name || recommendation.selected_vehicle_id || "None"}</div>
                  <div><strong>Volunteer Pairings: </strong>{recommendation.selected_volunteer_ids?.join(", ") || "None"}</div>
                  <div><strong>Recommended Route Type: </strong>{recommendation.recommended_route_type}</div>
                  <div style={{ marginTop: "0.5rem", fontSize: "0.75rem", color: "var(--text-muted)", display: "flex", gap: "0.75rem" }}>
                    <span>R_time: {recommendation.reward_components?.r_time}</span>
                    <span>R_safety: {recommendation.reward_components?.r_safety}</span>
                    <span>R_util: {recommendation.reward_components?.r_utilization}</span>
                    <span>R_comp: {recommendation.reward_components?.r_completion}</span>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-success"
                  style={{ width: "100%", marginTop: "0.85rem" }}
                  onClick={handleApplyRecommendation}
                  disabled={applying}
                >
                  <ShieldCheck size={15} /> {applying ? "Dispatching..." : "Apply & Dispatch with Safety Check"}
                </button>
              </div>
            )}
          </div>

          {/* Right Column: Real Operational Agents */}
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div className="card">
              <div className="card-header">
                <h3 style={{ fontSize: "0.95rem", fontWeight: 600 }}>
                  Registered Field Fleet Agents ({vehicles.length})
                </h3>
              </div>

              <div className="table-container" style={{ maxHeight: "200px", overflowY: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Vehicle ID</th>
                      <th>Designation</th>
                      <th>Type</th>
                      <th>Capacity</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {vehicles.map(v => (
                      <tr key={v.vehicle_id}>
                        <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }}>{v.vehicle_id}</td>
                        <td>{v.vehicle_name}</td>
                        <td><span className="badge badge-info">{v.vehicle_type}</span></td>
                        <td>{v.capacity_tonnes}t</td>
                        <td>
                          <span className={`badge ${v.availability === "AVAILABLE" ? "badge-safe" : "badge-warning"}`}>
                            {v.availability}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 style={{ fontSize: "0.95rem", fontWeight: 600 }}>
                  Registered Volunteer Force Agents ({volunteers.length})
                </h3>
              </div>

              <div className="table-container" style={{ maxHeight: "200px", overflowY: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Volunteer ID</th>
                      <th>Name</th>
                      <th>Station</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {volunteers.map(vol => (
                      <tr key={vol.volunteer_id}>
                        <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }}>{vol.volunteer_id}</td>
                        <td>{vol.name}</td>
                        <td>{vol.current_location || "Unassigned"}</td>
                        <td>
                          <span className={`badge ${vol.availability === "AVAILABLE" ? "badge-safe" : "badge-neutral"}`}>
                            {vol.availability}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
