import React, { useState, useEffect } from "react";
import {
  Smartphone,
  Wifi,
  WifiOff,
  MapPin,
  Truck,
  Package,
  AlertTriangle,
  Play,
  Pause,
  CheckCircle,
  RotateCcw,
  Camera,
  X,
  Navigation,
  Compass,
  Search,
  ShieldCheck,
  RefreshCw
} from "lucide-react";
import { api, queueOfflineEvent, getOfflineQueue } from "../services/api";
import DisasterMap from "../components/DisasterMap";

export default function FieldAppPage() {
  const [missions, setMissions] = useState([]);
  const [activeMission, setActiveMission] = useState(null);
  const [isOffline, setIsOffline] = useState(false);
  const [offlineCount, setOfflineCount] = useState(0);
  const [showReportHazard, setShowReportHazard] = useState(false);
  const [hazardForm, setHazardForm] = useState({
    hazard_type: "blocked_road",
    severity: "CRITICAL",
    notes: "Fallen debris blocking both lanes"
  });

  // Volunteer Origin & Routing State (Section 10, 11, 15, 16)
  const [originMode, setOriginMode] = useState("device"); // "device", "search", "manual", "map"
  const [searchQuery, setSearchQuery] = useState("");
  const [originName, setOriginName] = useState("Command Depot");
  const [originLat, setOriginLat] = useState(11.0168);
  const [originLng, setOriginLng] = useState(76.9558);
  const [volunteerRoute, setVolunteerRoute] = useState(null);
  const [calculatingRoute, setCalculatingRoute] = useState(false);
  const [roads, setRoads] = useState([]);
  const [hazards, setHazards] = useState([]);

  const loadFieldData = async () => {
    try {
      const [mRes, rdRes, hzRes, regRes] = await Promise.all([
        api.getMissions(),
        api.getRoads(),
        api.getHazards(),
        api.getRegionStatus()
      ]);
      setMissions(mRes.data);
      setRoads(rdRes.data || []);
      setHazards(hzRes.data || []);
      if (mRes.data.length > 0) {
        const found = mRes.data.find(m => m.status === "IN_PROGRESS" || m.status === "ASSIGNED") || mRes.data[0];
        setActiveMission(found);
        if (found.pickup_lat && found.pickup_lng && originName === "Command Depot") {
          setOriginLat(found.pickup_lat);
          setOriginLng(found.pickup_lng);
          setOriginName(found.pickup_point_name || "Command Depot");
        }
      } else if (regRes.data && originName === "Command Depot") {
        setOriginLat(regRes.data.latitude);
        setOriginLng(regRes.data.longitude);
        setOriginName(regRes.data.city_name || "Command Depot");
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadFieldData();
    const isSimOffline = localStorage.getItem("simulate_offline") === "true";
    setIsOffline(isSimOffline || !navigator.onLine);
    setOfflineCount(getOfflineQueue().length);
    const onLive = () => loadFieldData();
    window.addEventListener("disaster-live-update", onLive);
    return () => window.removeEventListener("disaster-live-update", onLive);
  }, []);

  const handleUseDeviceLocation = () => {
    if (!navigator.geolocation) {
      alert("Geolocation is not supported by this browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setOriginLat(pos.coords.latitude);
        setOriginLng(pos.coords.longitude);
        setOriginName("Current Device GPS");
        alert(`Location acquired: [${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)}]`);
      },
      (err) => {
        alert("Unable to retrieve GPS location: " + err.message);
      },
      { timeout: 8000 }
    );
  };

  const handleSearchLocation = async () => {
    if (!searchQuery.trim()) return;
    try {
      const res = await api.geocodeLocation({ location: searchQuery });
      if (res.data.latitude && res.data.longitude) {
        setOriginLat(res.data.latitude);
        setOriginLng(res.data.longitude);
        setOriginName(res.data.formatted_address || res.data.location_name);
      } else if (res.data.is_ambiguous) {
        alert(res.data.ambiguity_message);
      } else {
        alert("Location not found.");
      }
    } catch (e) {
      alert("Error searching location");
    }
  };

  const handleCalculateVolunteerRoute = async () => {
    if (!activeMission) return;
    setCalculatingRoute(true);
    try {
      const res = await api.getVolunteerRoute({
        origin_lat: originLat,
        origin_lng: originLng,
        origin_name: originName,
        destination_lat: activeMission.destination_lat,
        destination_lng: activeMission.destination_lng,
        destination_name: activeMission.destination_name,
        mission_id: activeMission.mission_id
      });
      setVolunteerRoute(res.data);
      loadFieldData();
    } catch (e) {
      alert("Error calculating safe route: " + (e.response?.data?.detail || e.message));
    } finally {
      setCalculatingRoute(false);
    }
  };

  const handleAction = async (newStatus) => {
    if (!activeMission) return;

    if (isOffline) {
      queueOfflineEvent("Mission", activeMission.mission_id, "UPDATE", { status: newStatus });
      setActiveMission({ ...activeMission, status: newStatus });
      setOfflineCount(getOfflineQueue().length);
      alert(`[OFFLINE] Status '${newStatus}' queued in local tablet journal. Will sync upon reconnection.`);
      return;
    }

    try {
      await api.updateMission(activeMission.mission_id, { status: newStatus });
      loadFieldData();
    } catch (e) {
      alert("Error updating mission");
    }
  };

  const handleReportHazard = async (e) => {
    e.preventDefault();
    if (isOffline) {
      queueOfflineEvent("HazardEvent", `HAZ-FIELD-${Date.now()}`, "CREATE", hazardForm);
      setOfflineCount(getOfflineQueue().length);
      setShowReportHazard(false);
      alert(`[OFFLINE] Hazard observation '${hazardForm.hazard_type}' queued in local edge storage.`);
      return;
    }

    try {
      await api.createHazard({
        hazard_type: hazardForm.hazard_type,
        severity: hazardForm.severity,
        confidence: 0.95,
        latitude: activeMission?.destination_lat || 11.0168,
        longitude: activeMission?.destination_lng || 76.9558,
        source: "Manual report (Field Volunteer)",
        status: "UNCONFIRMED"
      });
      setShowReportHazard(false);
      alert("Hazard reported to Command Centre. Operators will verify passability.");
      loadFieldData();
    } catch (e) {
      alert("Error reporting hazard");
    }
  };

  return (
    <div style={{ maxWidth: "540px", margin: "0 auto", display: "flex", flexDirection: "column", gap: "1rem" }}>
      {/* Device Header */}
      <div className="card" style={{ padding: "0.75rem 1rem", display: "flex", justifyContent: "space-between", alignItems: "center", background: "#0c1322" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
          <img
            src="/assets/logo.png"
            alt="AI Disaster Relief logo"
            style={{ width: 40, height: 40, objectFit: "contain", borderRadius: "50%", flexShrink: 0 }}
          />
          <div>
            <strong style={{ fontSize: "0.875rem", display: "block", color: "var(--text-primary)" }}>AI Disaster Relief</strong>
            <span style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>Volunteer Terminal & Autonomous Routing</span>
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          {isOffline ? (
            <span className="badge badge-warning" style={{ display: "flex", alignItems: "center", gap: "0.25rem" }}>
              <WifiOff size={12} /> OFFLINE ({offlineCount} queued)
            </span>
          ) : (
            <span className="badge badge-safe" style={{ display: "flex", alignItems: "center", gap: "0.25rem" }}>
              <Wifi size={12} /> CONNECTED
            </span>
          )}
        </div>
      </div>

      {/* Select Mission Dropdown */}
      <div className="form-group" style={{ margin: 0 }}>
        <label className="form-label" style={{ fontSize: "0.75rem" }}>SELECT ACTIVE FIELD MISSION</label>
        <select
          className="form-select"
          value={activeMission?.mission_id || ""}
          onChange={e => {
            const m = missions.find(x => x.mission_id === e.target.value);
            if (m) {
              setActiveMission(m);
              setVolunteerRoute(null);
            }
          }}
        >
          {missions.map(m => (
            <option key={m.mission_id} value={m.mission_id}>
              {m.title} ({m.status})
            </option>
          ))}
        </select>
      </div>

      {activeMission ? (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: "1rem", border: "1px solid var(--border-default)" }}>
          {/* Mission Status Header */}
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.75rem" }}>
            <div>
              <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
                {activeMission.mission_id}
              </div>
              <h2 style={{ fontSize: "1.1rem", fontWeight: 700, margin: "0.2rem 0" }}>
                {activeMission.title}
              </h2>
            </div>
            <span className={`badge ${
              activeMission.status === "IN_PROGRESS" ? "badge-safe" :
              activeMission.status === "REASSIGNED" ? "badge-warning" : "badge-info"
            }`}>
              {activeMission.status}
            </span>
          </div>

          {/* Section 10: Volunteer Starting Origin Capture */}
          <div style={{ background: "rgba(15, 23, 42, 0.7)", padding: "0.85rem", borderRadius: "0.375rem", border: "1px solid var(--border-subtle)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", marginBottom: "0.5rem" }}>
              <Navigation size={15} color="#00E5FF" />
              <strong style={{ fontSize: "0.825rem", color: "var(--text-primary)" }}>Where are you starting from?</strong>
            </div>

            {/* Origin Mode Tabs */}
            <div style={{ display: "flex", gap: "0.35rem", marginBottom: "0.6rem" }}>
              <button
                className={`btn ${originMode === "device" ? "btn-primary" : "btn-secondary"}`}
                style={{ fontSize: "0.7rem", padding: "0.2rem 0.45rem" }}
                onClick={() => {
                  setOriginMode("device");
                  handleUseDeviceLocation();
                }}
              >
                Device GPS
              </button>
              <button
                className={`btn ${originMode === "search" ? "btn-primary" : "btn-secondary"}`}
                style={{ fontSize: "0.7rem", padding: "0.2rem 0.45rem" }}
                onClick={() => setOriginMode("search")}
              >
                Search Address
              </button>
              <button
                className={`btn ${originMode === "manual" ? "btn-primary" : "btn-secondary"}`}
                style={{ fontSize: "0.7rem", padding: "0.2rem 0.45rem" }}
                onClick={() => setOriginMode("manual")}
              >
                Enter Lat/Lng
              </button>
            </div>

            {originMode === "search" && (
              <div style={{ display: "flex", gap: "0.4rem", marginBottom: "0.5rem" }}>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. Coimbatore Bus Stand, Mettupalayam..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  style={{ fontSize: "0.75rem", padding: "0.35rem 0.6rem" }}
                />
                <button className="btn btn-secondary" onClick={handleSearchLocation} style={{ padding: "0.35rem 0.6rem" }}>
                  <Search size={13} />
                </button>
              </div>
            )}

            {originMode === "manual" && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.4rem", marginBottom: "0.5rem" }}>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  placeholder="Latitude"
                  value={originLat}
                  onChange={(e) => setOriginLat(parseFloat(e.target.value))}
                  style={{ fontSize: "0.75rem", padding: "0.35rem 0.6rem" }}
                />
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  placeholder="Longitude"
                  value={originLng}
                  onChange={(e) => setOriginLng(parseFloat(e.target.value))}
                  style={{ fontSize: "0.75rem", padding: "0.35rem 0.6rem" }}
                />
              </div>
            )}

            <div style={{ fontSize: "0.78rem", color: "var(--text-secondary)", marginBottom: "0.5rem" }}>
              <span>📍 <strong>Origin:</strong> {originName} ({originLat.toFixed(4)}, {originLng.toFixed(4)})</span>
            </div>

            <button
              className="btn btn-primary"
              style={{ width: "100%", fontSize: "0.75rem", padding: "0.45rem" }}
              onClick={handleCalculateVolunteerRoute}
              disabled={calculatingRoute}
            >
              {calculatingRoute ? <RefreshCw className="spin" size={13} /> : <Compass size={13} />}
              Calculate Hazard-Aware Safe Route
            </button>
          </div>

          {/* Volunteer Map & Live Route Status (Section 15 & 16) */}
          <div style={{ height: "220px", borderRadius: "0.375rem", overflow: "hidden", border: "1px solid var(--border-default)" }}>
            <DisasterMap
              roads={roads}
              hazards={hazards}
              volunteerLocation={{ latitude: originLat, longitude: originLng, name: originName }}
              activeRoutes={volunteerRoute ? [{
                route_id: volunteerRoute.route_id,
                origin_name: originName,
                destination_name: activeMission.destination_name,
                waypoint_coordinates: volunteerRoute.waypoints,
                total_distance_km: volunteerRoute.total_distance_km,
                estimated_time_min: volunteerRoute.estimated_time_min,
                status: volunteerRoute.route_status,
                route_type: "SAFE_VOLUNTEER"
              }] : []}
              incidentLocation={{
                latitude: activeMission.destination_lat,
                longitude: activeMission.destination_lng,
                label: activeMission.destination_name
              }}
              center={[originLat, originLng]}
            />
          </div>

          {/* Route Status Notice */}
          {volunteerRoute ? (
            <div style={{
              background: volunteerRoute.is_safe_route_available ? "rgba(16, 185, 129, 0.1)" : "rgba(239, 68, 68, 0.1)",
              border: `1px solid ${volunteerRoute.is_safe_route_available ? "#10b981" : "#ef4444"}`,
              borderRadius: "0.375rem",
              padding: "0.65rem 0.85rem",
              fontSize: "0.8rem"
            }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span className={`badge ${volunteerRoute.is_safe_route_available ? "badge-safe" : "badge-critical"}`}>
                  ROUTE: {volunteerRoute.route_status}
                </span>
                <span style={{ fontSize: "0.72rem", color: "#34d399", fontWeight: 700 }}>
                  {volunteerRoute.avoided_roads_text}
                </span>
              </div>
              <div style={{ marginTop: "4px" }}>
                <strong>Distance:</strong> {volunteerRoute.total_distance_km} km &bull; <strong>ETA:</strong> {volunteerRoute.estimated_time_min} min
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--text-muted)", marginTop: "2px" }}>
                {volunteerRoute.message}
              </div>
            </div>
          ) : activeMission.route && (
            <div style={{
              background: "rgba(15, 23, 42, 0.5)",
              border: "1px solid var(--border-subtle)",
              borderRadius: "0.375rem",
              padding: "0.6rem 0.75rem",
              fontSize: "0.8rem"
            }}>
              <strong>Route Status: {activeMission.route.status}</strong>
              <div>Distance: {activeMission.route.total_distance_km}km &bull; ETA: {activeMission.route.estimated_time_min}min</div>
            </div>
          )}

          {/* Requested Supplies */}
          <div style={{ background: "var(--bg-surface-elevated)", padding: "0.75rem", borderRadius: "0.375rem" }}>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginBottom: "0.35rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <Package size={14} /> DEMANDED RELIEF CARGO
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
              {activeMission.requested_supplies?.map((s, idx) => (
                <span key={idx} className="badge badge-neutral" style={{ fontSize: "0.75rem" }}>
                  {s.type}: {s.quantity} {s.unit}
                </span>
              ))}
            </div>
          </div>

          {/* Field Operational Buttons */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginTop: "0.5rem" }}>
            {activeMission.status === "PENDING" && (
              <button className="btn btn-primary" onClick={() => handleAction("ASSIGNED")}>
                Accept Mission
              </button>
            )}

            {activeMission.status === "ASSIGNED" && (
              <button className="btn btn-success" onClick={() => handleAction("IN_PROGRESS")}>
                <Play size={14} /> Start Mission
              </button>
            )}

            {activeMission.status === "IN_PROGRESS" && (
              <>
                <button className="btn btn-secondary" onClick={() => handleAction("PAUSED")}>
                  <Pause size={14} /> Pause
                </button>
                <button className="btn btn-success" onClick={() => handleAction("COMPLETED")}>
                  <CheckCircle size={14} /> Complete
                </button>
              </>
            )}

            {activeMission.status === "PAUSED" && (
              <button className="btn btn-primary" onClick={() => handleAction("IN_PROGRESS")}>
                <Play size={14} /> Resume
              </button>
            )}

            <button
              className="btn btn-secondary"
              style={{ gridColumn: "span 2" }}
              onClick={() => setShowReportHazard(true)}
            >
              <AlertTriangle size={14} color="#f59e0b" /> Report Hazard in Field
            </button>
          </div>
        </div>
      ) : (
        <div className="card" style={{ textAlign: "center", padding: "2rem", color: "var(--text-muted)" }}>
          No missions available. Create an incident plan with the AI Coordinator first.
        </div>
      )}

      {/* Report Hazard Modal */}
      {showReportHazard && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.8)",
            backdropFilter: "blur(4px)",
            zIndex: 9999,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem",
          }}
        >
          <div className="card" style={{ maxWidth: "400px", width: "100%", display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3 style={{ fontSize: "1rem", fontWeight: 700, margin: 0, display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <AlertTriangle size={16} color="#ef4444" /> Field Hazard Report
              </h3>
              <button className="btn btn-secondary" style={{ padding: "0.2rem 0.5rem" }} onClick={() => setShowReportHazard(false)}>
                <X size={14} />
              </button>
            </div>

            <form onSubmit={handleReportHazard} style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label">Hazard Type</label>
                <select
                  className="form-select"
                  value={hazardForm.hazard_type}
                  onChange={(e) => setHazardForm({ ...hazardForm, hazard_type: e.target.value })}
                >
                  <option value="flood_water">Flooded Road / High Water</option>
                  <option value="blocked_road">Blocked Road</option>
                  <option value="debris">Debris / Fallen Trees</option>
                  <option value="damaged_structure">Damaged Bridge / Structure</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Severity</label>
                <select
                  className="form-select"
                  value={hazardForm.severity}
                  onChange={(e) => setHazardForm({ ...hazardForm, severity: e.target.value })}
                >
                  <option value="CRITICAL">CRITICAL (Completely Impassable)</option>
                  <option value="HIGH">HIGH (Dangerous)</option>
                  <option value="MEDIUM">MEDIUM (Caution)</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Observation Notes</label>
                <textarea
                  className="form-textarea"
                  rows={3}
                  value={hazardForm.notes}
                  onChange={(e) => setHazardForm({ ...hazardForm, notes: e.target.value })}
                />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "0.5rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowReportHazard(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Submit Hazard
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
