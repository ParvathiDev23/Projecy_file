import React, { useState, useEffect } from "react";
import { Truck, Plus, Fuel, Gauge, AlertCircle, X } from "lucide-react";
import { api } from "../services/api";

export default function VehiclesPage() {
  const [vehicles, setVehicles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    vehicle_name: "",
    vehicle_type: "Relief Truck",
    capacity_tonnes: 5.0,
    fuel_level: 100.0,
    current_location: "",
    availability: "AVAILABLE"
  });

  useEffect(() => {
    loadVehicles();
  }, []);

  const loadVehicles = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getVehicles();
      setVehicles(res.data);
    } catch (e) {
      console.error(e);
      setError("Unable to load vehicles. Retry.");
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createVehicle(form);
      setShowModal(false);
      setForm({ vehicle_name: "", vehicle_type: "Relief Truck", capacity_tonnes: 5.0, fuel_level: 100.0, current_location: "", availability: "AVAILABLE" });
      loadVehicles();
    } catch (e) {
      alert("Error adding vehicle");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Truck size={22} color="#10b981" /> Fleet & Vehicle Logistics Management
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Heterogeneous Fleet &bull; Relief Trucks, Ambulances, Aerial Drones, Mobile Vans
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={16} /> Register Vehicle
        </button>
      </div>

      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Vehicle ID</th>
              <th>Vehicle Designation</th>
              <th>Type</th>
              <th>Rated Capacity</th>
              <th>Fuel / Battery</th>
              <th>Base Location</th>
              <th>Status</th>
              <th>Current Mission</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={8} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  Loading vehicles...
                </td>
              </tr>
            ) : error ? (
              <tr>
                <td colSpan={8} style={{ textAlign: "center", padding: "2.5rem", color: "#f87171" }}>
                  {error} <button className="btn btn-secondary" style={{ marginLeft: "0.5rem" }} onClick={loadVehicles}>Retry</button>
                </td>
              </tr>
            ) : vehicles.length === 0 ? (
              <tr>
                <td colSpan={8} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No vehicles registered.
                </td>
              </tr>
            ) : (
              vehicles.map(v => (
                <tr key={v.vehicle_id}>
                  <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "#60a5fa" }}>{v.vehicle_id}</td>
                  <td><strong>{v.vehicle_name}</strong></td>
                  <td>
                    <span className="badge badge-info">{v.vehicle_type}</span>
                  </td>
                  <td><strong>{v.capacity_tonnes} tonnes</strong></td>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                      <Fuel size={14} color={v.fuel_level < 30 ? "#ef4444" : "#10b981"} />
                      <span style={{ fontFamily: "var(--font-mono)" }}>{v.fuel_level}%</span>
                    </div>
                  </td>
                  <td>{v.current_location || "Unassigned"}</td>
                  <td>
                    <span className={`badge ${
                      v.availability === "AVAILABLE" ? "badge-safe" :
                      v.availability === "ASSIGNED" ? "badge-info" :
                      v.availability === "MAINTENANCE" ? "badge-warning" : "badge-critical"
                    }`}>
                      {v.availability}
                    </span>
                  </td>
                  <td style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                    {v.current_mission_id || "Unassigned"}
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
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700 }}>Commission New Vehicle</h3>
              <button onClick={() => setShowModal(false)}><X size={20} color="var(--text-muted)" /></button>
            </div>
            <form onSubmit={handleCreate}>
              <div className="form-group">
                <label className="form-label">Vehicle Name</label>
                <input required className="form-input" placeholder="e.g. Relief Unit Alpha-1" value={form.vehicle_name} onChange={e => setForm({ ...form, vehicle_name: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Vehicle Category</label>
                <select className="form-select" value={form.vehicle_type} onChange={e => setForm({ ...form, vehicle_type: e.target.value })}>
                  <option value="Relief Truck">Relief Truck (Heavy Transport)</option>
                  <option value="Ambulance">Emergency Ambulance</option>
                  <option value="Drone">AeroSupply Drone</option>
                  <option value="Supply Van">Mobile Supply Van</option>
                  <option value="Other">Other Specialized Vehicle</option>
                </select>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                <div className="form-group">
                  <label className="form-label">Payload Capacity (Tonnes)</label>
                  <input type="number" step="0.1" className="form-input" value={form.capacity_tonnes} onChange={e => setForm({ ...form, capacity_tonnes: parseFloat(e.target.value) })} />
                </div>
                <div className="form-group">
                  <label className="form-label">Fuel Level (%)</label>
                  <input type="number" min="0" max="100" className="form-input" value={form.fuel_level} onChange={e => setForm({ ...form, fuel_level: parseFloat(e.target.value) })} />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Commission Vehicle</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
