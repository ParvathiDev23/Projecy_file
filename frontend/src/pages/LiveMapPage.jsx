import React, { useState, useEffect } from "react";
import { api } from "../services/api";
import DisasterMap from "../components/DisasterMap";
import { Layers, RefreshCw, AlertCircle, ShieldAlert } from "lucide-react";

export default function LiveMapPage() {
  const [disasters, setDisasters] = useState([]);
  const [hazards, setHazards] = useState([]);
  const [roads, setRoads] = useState([]);
  const [missions, setMissions] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [regionStatus, setRegionStatus] = useState(null);
  const [loading, setLoading] = useState(true);

  // Filters
  const [showDisasters, setShowDisasters] = useState(true);
  const [showHazards, setShowHazards] = useState(true);
  const [showRoads, setShowRoads] = useState(true);
  const [showMissions, setShowMissions] = useState(true);
  const [showVehicles, setShowVehicles] = useState(true);
  const [showRoutes, setShowRoutes] = useState(true);

  const loadMapEntities = async () => {
    try {
      const [dRes, hRes, rRes, mRes, vRes, rtRes, regRes] = await Promise.all([
        api.getDisasters(),
        api.getHazards(),
        api.getRoads(),
        api.getMissions(),
        api.getVehicles(),
        api.getRoutes(),
        api.getRegionStatus(),
      ]);
      setDisasters(dRes.data);
      setHazards(hRes.data);
      setRoads(rRes.data);
      setMissions(mRes.data);
      setVehicles(vRes.data);
      setRoutes(rtRes.data);
      setRegionStatus(regRes.data);
    } catch (e) {
      console.error("Map entities fetch error", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMapEntities();
    const onLive = () => loadMapEntities();
    window.addEventListener("disaster-live-update", onLive);
    const interval = setInterval(() => {
      if (document.visibilityState === "visible") {
        loadMapEntities();
      }
    }, 10000);
    return () => {
      window.removeEventListener("disaster-live-update", onLive);
      clearInterval(interval);
    };
  }, []);

  const handleConfirmHazard = async (id) => {
    await api.confirmHazard(id, { action: "CONFIRM", review_notes: "Confirmed from Live Map", block_road: true });
    loadMapEntities();
  };

  const handleRejectHazard = async (id) => {
    await api.rejectHazard(id, { action: "REJECT", review_notes: "Operator marked as false positive" });
    loadMapEntities();
  };

  const handleRoadToggle = async (id, status) => {
    await api.updateRoadStatus(id, { availability: status, trigger_reroute: true });
    loadMapEntities();
  };

  return (
    <div style={{ height: "calc(100vh - 110px)", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      {/* Top Filter Bar */}
      <div className="card" style={{ padding: "0.6rem 1rem", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontWeight: 600, fontSize: "0.875rem" }}>
            <Layers size={16} color="#3b82f6" /> Map Layers:
          </div>
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.8rem", cursor: "pointer" }}>
            <input type="checkbox" checked={showDisasters} onChange={e => setShowDisasters(e.target.checked)} />
            Disasters ({disasters.length})
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.8rem", cursor: "pointer" }}>
            <input type="checkbox" checked={showHazards} onChange={e => setShowHazards(e.target.checked)} />
            Hazards ({hazards.length})
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.8rem", cursor: "pointer" }}>
            <input type="checkbox" checked={showRoads} onChange={e => setShowRoads(e.target.checked)} />
            Road Graph ({roads.length})
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.8rem", cursor: "pointer" }}>
            <input type="checkbox" checked={showMissions} onChange={e => setShowMissions(e.target.checked)} />
            Missions ({missions.length})
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.8rem", cursor: "pointer" }}>
            <input type="checkbox" checked={showVehicles} onChange={e => setShowVehicles(e.target.checked)} />
            Fleet ({vehicles.length})
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.8rem", cursor: "pointer" }}>
            <input type="checkbox" checked={showRoutes} onChange={e => setShowRoutes(e.target.checked)} />
            Active Paths
          </label>
        </div>

        <button className="btn btn-secondary" style={{ fontSize: "0.75rem", padding: "0.3rem 0.6rem" }} onClick={loadMapEntities}>
          <RefreshCw size={13} /> Refresh Data
        </button>
      </div>

      {/* Fullscreen Map Frame */}
      <div style={{ flex: 1, minHeight: 0, border: "1px solid var(--border-subtle)", borderRadius: "0.5rem", overflow: "hidden" }}>
        <DisasterMap
          disasters={showDisasters ? disasters : []}
          hazards={showHazards ? hazards : []}
          roads={showRoads ? roads : []}
          missions={showMissions ? missions : []}
          vehicles={showVehicles ? vehicles : []}
          activeRoutes={showRoutes ? routes.filter(r => r.status === "ACTIVE" || r.status === "INVALIDATED") : []}
          center={regionStatus ? [regionStatus.latitude, regionStatus.longitude] : null}
          onConfirmHazard={handleConfirmHazard}
          onRejectHazard={handleRejectHazard}
          onRoadStatusToggle={handleRoadToggle}
        />
      </div>
    </div>
  );
}
