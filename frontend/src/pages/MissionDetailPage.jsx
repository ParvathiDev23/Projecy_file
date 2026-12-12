import React, { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import {
  ShieldAlert,
  ArrowLeft,
  Truck,
  Users,
  Route,
  AlertTriangle,
  RotateCcw,
  CheckCircle,
  Clock,
  MapPin,
  Package
} from "lucide-react";
import { api } from "../services/api";
import DisasterMap from "../components/DisasterMap";

export default function MissionDetailPage() {
  const { id } = useParams();
  const [mission, setMission] = useState(null);
  const [roads, setRoads] = useState([]);
  const [hazards, setHazards] = useState([]);
  const [historyRoutes, setHistoryRoutes] = useState([]);
  const [recalculating, setRecalculating] = useState(false);

  useEffect(() => {
    loadMission();
  }, [id]);

  const loadMission = async () => {
    try {
      const [mRes, rRes, hRes, rtRes] = await Promise.all([
        api.getMission(id),
        api.getRoads(),
        api.getHazards(),
        api.getRoutes({ mission_id: id })
      ]);
      setMission(mRes.data);
      setRoads(rRes.data);
      setHazards(hRes.data);
      setHistoryRoutes(rtRes.data);
    } catch (e) {
      console.error(e);
    }
  };

  const handleDynamicRecalculate = async () => {
    const reason = prompt("Enter justification for dynamic re-routing:", "Road closure detected on active sector");
    if (!reason) return;
    setRecalculating(true);
    try {
      const res = await api.recalculateRoute(id, reason);
      loadMission();
      alert(`Dynamic Re-routing complete! ${res.data.reason_for_change || 'Route updated.'}`);
    } catch (e) {
      alert("Error calculating dynamic alternative route");
    } finally {
      setRecalculating(false);
    }
  };

  if (!mission) {
    return <div style={{ padding: "2rem", color: "var(--text-muted)" }}>Loading mission details...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      {/* Breadcrumb & Actions */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <Link to="/missions" className="btn btn-secondary" style={{ padding: "0.4rem 0.6rem" }}>
            <ArrowLeft size={16} /> Back
          </Link>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <h1 style={{ fontSize: "1.25rem", fontWeight: 700 }}>{mission.title}</h1>
              <span className={`badge ${
                mission.status === "COMPLETED" ? "badge-safe" :
                mission.status === "IN_PROGRESS" ? "badge-info" :
                mission.status === "REASSIGNED" ? "badge-warning" : "badge-neutral"
              }`}>
                {mission.status}
              </span>
            </div>
            <div style={{ fontSize: "0.8125rem", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
              ID: {mission.mission_id} &bull; Disaster: {mission.disaster_id}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", gap: "0.5rem" }}>
          <button
            className="btn btn-primary"
            onClick={handleDynamicRecalculate}
            disabled={recalculating}
          >
            <RotateCcw size={15} /> Recalculate Route
          </button>
          {mission.status !== "COMPLETED" && (
            <button
              className="btn btn-success"
              onClick={() => api.completeMission(mission.mission_id).then(loadMission)}
            >
              <CheckCircle size={15} /> Mark Complete
            </button>
          )}
        </div>
      </div>

      {/* Main Grid: Details Left, Map Right */}
      <div style={{ display: "grid", gridTemplateColumns: "1.2fr 1.8fr", gap: "1.5rem" }}>
        {/* Left Column: Mission Spec & Resource Allocation */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.75rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <MapPin size={16} color="#3b82f6" /> Logistics Path
            </h3>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem", fontSize: "0.85rem" }}>
              <div>
                <strong style={{ color: "var(--text-secondary)" }}>Pickup Depot: </strong>
                {mission.pickup_point_name} ({mission.pickup_lat}, {mission.pickup_lng})
              </div>
              <div>
                <strong style={{ color: "var(--text-secondary)" }}>Destination: </strong>
                {mission.destination_name} ({mission.destination_lat}, {mission.destination_lng})
              </div>
              <div>
                <strong style={{ color: "var(--text-secondary)" }}>Priority Level: </strong>
                <span className={`badge ${mission.priority === "CRITICAL" ? "badge-critical" : "badge-info"}`}>
                  {mission.priority}
                </span>
              </div>
            </div>
          </div>

          {/* Assigned Fleet & Volunteer Team */}
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.75rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Truck size={16} color="#10b981" /> Assigned Field Resources
            </h3>
            <div style={{ fontSize: "0.85rem", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              <div>
                <strong style={{ color: "var(--text-secondary)" }}>Assigned Vehicle: </strong>
                {mission.assigned_vehicle_id ? (
                  <span style={{ color: "#34d399", fontWeight: 600 }}>{mission.assigned_vehicle_id}</span>
                ) : (
                  <span style={{ color: "var(--text-muted)" }}>None</span>
                )}
              </div>
              <div>
                <strong style={{ color: "var(--text-secondary)" }}>Volunteer Personnel: </strong>
                {mission.assigned_volunteers?.length > 0 ? (
                  <span>{mission.assigned_volunteers.join(", ")}</span>
                ) : (
                  <span style={{ color: "var(--text-muted)" }}>None</span>
                )}
              </div>
            </div>
          </div>

          {/* Requested Cargo Supplies */}
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.75rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <Package size={16} color="#f59e0b" /> Demanded Supplies
            </h3>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
              {mission.requested_supplies?.map((s, idx) => (
                <div key={idx} style={{ background: "var(--bg-surface-elevated)", border: "1px solid var(--border-subtle)", borderRadius: "0.375rem", padding: "0.4rem 0.6rem", fontSize: "0.8rem" }}>
                  <strong>{s.type}:</strong> {s.quantity} {s.unit}
                </div>
              ))}
            </div>
          </div>

          {/* Operational Notes */}
          {mission.progress_notes && (
            <div className="card" style={{ borderLeft: "3px solid #3b82f6" }}>
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginBottom: "0.2rem" }}>OPERATIONAL NOTES</div>
              <p style={{ fontSize: "0.85rem", margin: 0 }}>{mission.progress_notes}</p>
            </div>
          )}
        </div>

        {/* Right Column: Mission Route Visualization & History */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div className="card" style={{ height: "380px", padding: "0.75rem", display: "flex", flexDirection: "column" }}>
            <div className="card-header" style={{ marginBottom: "0.5rem" }}>
              <div className="card-title">
                <Route size={16} color="#06b6d4" />
                Active Mission Trajectory
              </div>
              {mission.route && (
                <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                  Distance: <strong>{mission.route.total_distance_km} km</strong> | ETA: <strong>{mission.route.estimated_time_min} min</strong>
                </span>
              )}
            </div>
            <div style={{ flex: 1, minHeight: 0 }}>
              <DisasterMap
                roads={roads}
                hazards={hazards}
                missions={[mission]}
                activeRoutes={historyRoutes}
              />
            </div>
          </div>

          {/* Route History & Changes */}
          <div className="card">
            <h3 style={{ fontSize: "0.95rem", fontWeight: 600, marginBottom: "0.75rem" }}>
              Route Plan Version History ({historyRoutes.length})
            </h3>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem", maxHeight: "200px", overflowY: "auto" }}>
              {historyRoutes.map((rt) => (
                <div
                  key={rt.route_id}
                  style={{
                    background: "var(--bg-surface-elevated)",
                    border: "1px solid var(--border-subtle)",
                    borderRadius: "0.375rem",
                    padding: "0.5rem 0.75rem",
                    fontSize: "0.8rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center"
                  }}
                >
                  <div>
                    <span style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: rt.status === "ACTIVE" ? "#34d399" : "#f87171" }}>
                      {rt.route_id}
                    </span>
                    <span style={{ marginLeft: "0.5rem", color: "var(--text-muted)" }}>({rt.route_type})</span>
                    {rt.invalidation_reason && (
                      <div style={{ color: "#f87171", fontSize: "0.75rem", marginTop: "2px" }}>
                        Reason: {rt.invalidation_reason}
                      </div>
                    )}
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <div>{rt.total_distance_km} km / {rt.estimated_time_min}m</div>
                    <span className={`badge ${rt.status === "ACTIVE" ? "badge-safe" : "badge-critical"}`}>
                      {rt.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
