import React, { useState, useRef, useEffect, useCallback } from "react";
import { MapContainer, TileLayer, Marker, Popup, Polyline, Polygon, Tooltip, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import { MapPin, Maximize2, Minimize2, Layers, Crosshair } from "lucide-react";

// Leaflet default icon fix
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png",
  iconUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png",
  shadowUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png",
});

// Helper for high-visibility glowing tactical markers
const createTacticalIcon = ({
  color,
  symbol,
  isCritical = false,
  badgeText = null,
  borderColor = "#ffffff"
}) => {
  const pulseClass = isCritical ? "marker-critical-pulse" : "";
  return L.divIcon({
    className: "custom-tactical-marker",
    html: `
      <div class="${pulseClass}" style="
        background: radial-gradient(circle at 35% 35%, ${color} 0%, rgba(10, 22, 40, 0.95) 100%);
        width: 32px;
        height: 32px;
        border-radius: 50%;
        border: 2px solid ${borderColor};
        box-shadow: 0 0 12px ${color}, inset 0 0 6px rgba(255,255,255,0.4);
        display: flex;
        align-items: center;
        justify-content: center;
        color: #ffffff;
        font-family: inherit;
        font-size: 13px;
        font-weight: 800;
        position: relative;
        text-shadow: 0 1px 3px rgba(0,0,0,0.8);
      ">
        <span>${symbol}</span>
        ${
          badgeText
            ? `<div style="
                position: absolute;
                top: -5px;
                right: -6px;
                background: #ef4444;
                color: #fff;
                font-size: 8px;
                padding: 1px 4px;
                border-radius: 9999px;
                font-weight: 900;
                border: 1px solid #fff;
                box-shadow: 0 0 5px rgba(239,68,68,0.8);
              ">${badgeText}</div>`
            : ""
        }
      </div>
    `,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -16],
  });
};

// Hazard icon determination by type
const getHazardIcon = (hazard) => {
  const type = (hazard.hazard_type || "").toUpperCase();
  if (type.includes("FLOOD") || type.includes("WATER")) {
    return createTacticalIcon({ color: "#0284c7", symbol: "🌊", borderColor: "#38bdf8" });
  }
  if (type.includes("BLOCK") || type.includes("ROAD")) {
    return createTacticalIcon({ color: "#dc2626", symbol: "⛔", borderColor: "#f87171" });
  }
  if (type.includes("DEBRIS") || type.includes("LANDSLIDE")) {
    return createTacticalIcon({ color: "#d97706", symbol: "⚠️", borderColor: "#fbbf24" });
  }
  if (type.includes("STRUCTURE") || type.includes("COLLAPSE") || type.includes("BUILDING")) {
    return createTacticalIcon({ color: "#ea580c", symbol: "🏚️", borderColor: "#fb923c" });
  }
  if (type.includes("TREE") || type.includes("POLE")) {
    return createTacticalIcon({ color: "#059669", symbol: "🌲", borderColor: "#34d399" });
  }
  return createTacticalIcon({ color: "#f59e0b", symbol: "!", borderColor: "#fde047" });
};

// Disaster severity icon
const getDisasterIcon = (disaster) => {
  const sev = (disaster.severity || "MEDIUM").toUpperCase();
  if (sev === "CRITICAL") {
    return createTacticalIcon({ color: "#ef4444", symbol: "⚠️", isCritical: true, borderColor: "#ff6b6b" });
  }
  if (sev === "HIGH") {
    return createTacticalIcon({ color: "#f97316", symbol: "🔥", borderColor: "#fdba74" });
  }
  if (sev === "MEDIUM") {
    return createTacticalIcon({ color: "#eab308", symbol: "⚡", borderColor: "#fef08a" });
  }
  return createTacticalIcon({ color: "#22c55e", symbol: "ℹ️", borderColor: "#86efac" });
};

const vehicleIcon = createTacticalIcon({ color: "#0ea5e9", symbol: "🚚", borderColor: "#7dd3fc" });
const missionIcon = createTacticalIcon({ color: "#10b981", symbol: "🎯", borderColor: "#6ee7b7" });

// Tile provider endpoints (No API key required)
const TILE_URLS = {
  satellite:
    import.meta.env.VITE_MAP_TILE_URL ||
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
  satelliteLabels:
    "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
};

// Sub-component to re-center the map if needed
function MapViewReset({ center, zoom }) {
  const map = useMap();
  const handleReset = () => {
    map.flyTo(center, zoom, { duration: 1.2 });
  };

  return (
    <button
      onClick={handleReset}
      className="map-ctrl-btn"
      title="Reset viewport to regional center"
      style={{ display: "flex", alignItems: "center", gap: "0.3rem" }}
    >
      <Crosshair size={13} color="#00BFFF" />
      <span>Center View</span>
    </button>
  );
}

// Sub-component to dynamically pan the map when city/center changes
function MapAutoViewport({ center, zoom }) {
  const map = useMap();
  const prevKey = useRef("");
  useEffect(() => {
    if (!center || center.length < 2) return;
    const key = `${Number(center[0]).toFixed(4)},${Number(center[1]).toFixed(4)},${zoom}`;
    if (prevKey.current && prevKey.current !== key) {
      map.flyTo(center, zoom, { duration: 0.9 });
    }
    prevKey.current = key;
  }, [center, zoom, map]);
  return null;
}

// Click handler sub-component
function MapEvents({ onMapClick }) {
  useMapEvents({
    click(e) {
      if (onMapClick) {
        onMapClick([e.latlng.lat, e.latlng.lng]);
      }
    },
  });
  return null;
}

export default function DisasterMap({
  disasters = [],
  hazards = [],
  roads = [],
  missions = [],
  vehicles = [],
  activeRoutes = [],
  affectedPolygon = null,
  incidentLocation = null,
  volunteerLocation = null,
  center = null,
  zoom = 12,
  height = "100%",
  onConfirmHazard,
  onRejectHazard,
  onRoadStatusToggle,
  onRefresh,
  onMapClick,
}) {
  const inferredCenter =
    center ||
    (incidentLocation
      ? [incidentLocation.latitude || incidentLocation[0], incidentLocation.longitude || incidentLocation[1]]
      : roads.length > 0
      ? [roads[0].start_lat, roads[0].start_lng]
      : vehicles.length > 0
      ? [vehicles[0].latitude, vehicles[0].longitude]
      : disasters.length > 0
      ? [disasters[0].latitude, disasters[0].longitude]
      : [11.0168, 76.9558]);
  const defaultCenter = inferredCenter;
  const containerRef = useRef(null);

  // Basemap selection: "satellite-labels"
  const [basemap, setBasemap] = useState("satellite-labels");
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Check if any operational records exist
  const hasAnyData =
    disasters.length > 0 ||
    hazards.length > 0 ||
    roads.length > 0 ||
    missions.length > 0 ||
    vehicles.length > 0 ||
    activeRoutes.length > 0 ||
    Boolean(affectedPolygon && affectedPolygon.length > 0) ||
    Boolean(incidentLocation) ||
    Boolean(volunteerLocation);

  // Handle Fullscreen toggle
  const toggleFullscreen = useCallback(() => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current
        .requestFullscreen()
        .then(() => setIsFullscreen(true))
        .catch((err) => console.error("Fullscreen request failed", err));
    } else {
      document
        .exitFullscreen()
        .then(() => setIsFullscreen(false))
        .catch((err) => console.error("Exit fullscreen failed", err));
    }
  }, []);

  useEffect(() => {
    const handleFsChange = () => {
      setIsFullscreen(!!document.fullscreenElement);
    };
    document.addEventListener("fullscreenchange", handleFsChange);
    return () => document.removeEventListener("fullscreenchange", handleFsChange);
  }, []);

  return (
    <div
      ref={containerRef}
      style={{
        height,
        width: "100%",
        borderRadius: isFullscreen ? "0" : "0.5rem",
        overflow: "hidden",
        position: "relative",
        background: "#050B18",
      }}
    >
      {/* Empty State Banner (database intentionally empty) */}
      {!hasAnyData && (
        <div
          style={{
            position: "absolute",
            top: "16px",
            left: "50%",
            transform: "translateX(-50%)",
            zIndex: 1000,
            background: "rgba(10, 22, 40, 0.88)",
            backdropFilter: "blur(14px)",
            WebkitBackdropFilter: "blur(14px)",
            border: "1px solid rgba(0, 191, 255, 0.35)",
            borderRadius: "0.5rem",
            padding: "0.5rem 1rem",
            color: "var(--text-secondary)",
            fontSize: "0.85rem",
            boxShadow: "0 0 20px rgba(0, 191, 255, 0.15)",
            display: "flex",
            alignItems: "center",
            gap: "0.5rem",
            pointerEvents: "none",
          }}
        >
          <MapPin size={16} color="#00BFFF" />
          <span>No operational data available.</span>
        </div>
      )}


      {/* Top Map Controls Toolbar */}
      <div className="map-toolbar-container">
        <button
          onClick={toggleFullscreen}
          className="map-ctrl-btn"
          title={isFullscreen ? "Exit Fullscreen" : "Toggle Fullscreen"}
        >
          {isFullscreen ? <Minimize2 size={13} color="#00BFFF" /> : <Maximize2 size={13} color="#00BFFF" />}
          <span>{isFullscreen ? "Exit Fullscreen" : "Fullscreen"}</span>
        </button>
      </div>

      {/* Professional Basemap Switcher HUD */}
      <div className="basemap-switcher-card">
        <div className="basemap-switcher-header">
          <Layers size={13} color="#00BFFF" />
          <span>BASE MAP</span>
        </div>

        <label
          className={`basemap-option ${basemap === "satellite-labels" ? "active" : ""}`}
          onClick={() => setBasemap("satellite-labels")}
        >
          <input
            type="radio"
            name="basemap-toggle"
            checked={basemap === "satellite-labels"}
            onChange={() => setBasemap("satellite-labels")}
          />
          <span>Satellite + Labels</span>
        </label>
      </div>

      {/* Main Leaflet Map Container */}
      <MapContainer
        center={defaultCenter}
        zoom={zoom}
        minZoom={3}
        maxZoom={20}
        attributionControl={false}
        style={{ height: "100%", width: "100%" }}
        scrollWheelZoom={true}
        touchZoom={true}
        doubleClickZoom={true}
      >
        <MapAutoViewport center={defaultCenter} zoom={zoom} />
        {/* Helper to center view */}
        <div style={{ position: "absolute", bottom: "16px", left: "16px", zIndex: 1000 }}>
          <MapViewReset center={defaultCenter} zoom={zoom} />
        </div>

        {/* ========================================================================= */}
        {/* BASEMAP LAYERS                                                            */}
        {/* ========================================================================= */}

        {/* Satellite + Labels Layer */}
        <TileLayer
          key="sat-labels-base"
          url={TILE_URLS.satellite}
          minZoom={3}
          maxNativeZoom={18}
          maxZoom={20}
          className="satellite-dark-tiles"
        />
        <TileLayer
          key="sat-labels-overlay"
          url={TILE_URLS.satelliteLabels}
          minZoom={3}
          maxNativeZoom={18}
          maxZoom={20}
          opacity={0.88}
        />

        {/* ========================================================================= */}
        {/* OPERATIONAL APPLICATION LAYERS                                            */}
        {/* ========================================================================= */}

        {/* 1. Road Graph Network */}
        {roads.map((road) => {
          let color = "#00E5FF"; // OPEN = vibrant cyan
          let dashArray = null;
          let weight = 4;
          let opacity = 0.85;

          if (road.availability === "BLOCKED") {
            color = "#ef4444"; // red
            dashArray = "6, 6";
            weight = 5;
            opacity = 0.95;
          } else if (road.availability === "RISKY") {
            color = "#f59e0b"; // orange
            weight = 4;
            opacity = 0.9;
          } else if (road.availability === "UNKNOWN") {
            color = "#94a3b8"; // gray
            weight = 3;
            opacity = 0.7;
          }

          const parsedGeom =
            typeof road.geometry === "string"
              ? (() => { try { return JSON.parse(road.geometry); } catch { return []; } })()
              : road.geometry;
          const positions =
            Array.isArray(parsedGeom) && parsedGeom.length >= 2
              ? parsedGeom
              : [
                  [road.start_lat, road.start_lng],
                  [road.end_lat, road.end_lng],
                ];

          return (
            <Polyline
              key={road.segment_id}
              positions={positions}
              pathOptions={{ color, weight, dashArray, opacity }}
            >
              <Popup>
                <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", marginBottom: "4px" }}>
                    <strong style={{ color: "#38bdf8", fontSize: "14px" }}>{road.name}</strong>
                    <span
                      style={{
                        background:
                          road.availability === "BLOCKED"
                            ? "#ef4444"
                            : road.availability === "RISKY"
                            ? "#f59e0b"
                            : "#00E5FF",
                        color: road.availability === "OPEN" ? "#0a1628" : "#ffffff",
                        padding: "2px 6px",
                        borderRadius: "4px",
                        fontSize: "10px",
                        fontWeight: "bold",
                      }}
                    >
                      {road.availability}
                    </span>
                  </div>
                  <div style={{ color: "#94a3b8", fontSize: "11px", marginBottom: "4px" }}>
                    ID: {road.segment_id}
                  </div>
                  <div style={{ color: "#e2e8f0" }}>
                    <strong>Risk Score:</strong> {road.risk_score} | <strong>Capacity:</strong> {road.capacity_tonnes}t<br />
                    <strong>Distance:</strong> {road.distance_km} km ({road.estimated_time_min} min)
                  </div>
                  {onRoadStatusToggle && (
                    <div style={{ marginTop: "10px", display: "flex", gap: "6px" }}>
                      {road.availability !== "BLOCKED" ? (
                        <button
                          style={{
                            background: "#dc2626",
                            color: "white",
                            padding: "4px 8px",
                            borderRadius: "4px",
                            fontSize: "11px",
                            border: "none",
                            cursor: "pointer",
                          }}
                          onClick={() => onRoadStatusToggle(road.segment_id, "BLOCKED")}
                        >
                          Mark BLOCKED
                        </button>
                      ) : (
                        <button
                          style={{
                            background: "#059669",
                            color: "white",
                            padding: "4px 8px",
                            borderRadius: "4px",
                            fontSize: "11px",
                            border: "none",
                            cursor: "pointer",
                          }}
                          onClick={() => onRoadStatusToggle(road.segment_id, "OPEN")}
                        >
                          Mark OPEN
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </Popup>
              <Tooltip sticky>{road.name}: {road.availability}</Tooltip>
            </Polyline>
          );
        })}

        {/* 2. Active Routing Paths */}
        {activeRoutes.map((rt) => {
          const isInvalid = rt.status === "INVALIDATED";
          const isAlt = rt.route_type === "ALTERNATIVE";
          const color = isInvalid ? "#ef4444" : isAlt ? "#c084fc" : "#00E5FF";
          const waypoints =
            typeof rt.waypoint_coordinates === "string"
              ? JSON.parse(rt.waypoint_coordinates || "[]")
              : rt.waypoint_coordinates || [];

          if (waypoints.length < 2) return null;

          return (
            <Polyline
              key={rt.route_id}
              positions={waypoints}
              pathOptions={{
                color,
                weight: isInvalid ? 5 : 6,
                dashArray: isInvalid ? "8, 8" : null,
                opacity: 0.95,
              }}
            >
              <Popup>
                <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "4px" }}>
                    <strong style={{ color: color }}>
                      {isInvalid ? "[INVALIDATED] " : ""}Route #{rt.route_id}
                    </strong>
                    <span style={{ fontSize: "10px", padding: "1px 5px", borderRadius: "3px", background: "rgba(0,191,255,0.2)", color: "#00E5FF" }}>
                      {rt.route_type || "PRIMARY"}
                    </span>
                  </div>
                  <div style={{ color: "#cbd5e1" }}>
                    <strong>Path:</strong> {rt.origin_name} &rarr; {rt.destination_name}<br />
                    <strong>Total Distance:</strong> {rt.total_distance_km} km | <strong>ETA:</strong> {rt.estimated_time_min} min
                  </div>
                  {rt.invalidation_reason && (
                    <div style={{ color: "#f87171", marginTop: "6px", fontSize: "11px", fontWeight: "bold" }}>
                      Invalidation Reason: {rt.invalidation_reason}
                    </div>
                  )}
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {/* 3. Disaster Incidents & Impact Boundaries */}
        {disasters.map((d) => {
          const poly = Array.isArray(d.affected_polygon)
            ? d.affected_polygon
            : (() => { try { return JSON.parse(d.affected_polygon || "[]"); } catch { return []; } })();
          return (
            <React.Fragment key={d.id}>
              {poly.length >= 3 && (
                <Polygon
                  positions={poly}
                  pathOptions={{
                    color: d.severity === "CRITICAL" ? "#ef4444" : "#f97316",
                    fillColor: d.severity === "CRITICAL" ? "#ef4444" : "#f97316",
                    fillOpacity: 0.16,
                    weight: 1.5,
                    dashArray: "4, 4",
                  }}
                />
              )}
              <Marker position={[d.latitude, d.longitude]} icon={getDisasterIcon(d)}>
                <Popup>
                  <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                    <span
                      style={{
                        background:
                          d.severity === "CRITICAL"
                            ? "#ef4444"
                            : d.severity === "HIGH"
                            ? "#f97316"
                            : d.severity === "LOW"
                            ? "#22c55e"
                            : "#eab308",
                        color: "white",
                        padding: "2px 6px",
                        borderRadius: "4px",
                        fontSize: "10px",
                        fontWeight: "bold",
                        letterSpacing: "0.05em",
                      }}
                    >
                      {d.severity} DISASTER
                    </span>
                    <h4 style={{ margin: "6px 0 2px", color: "#f8fafc" }}>{d.disaster_type}</h4>
                    <p style={{ margin: "0 0 4px", color: "#94a3b8", fontSize: "12px" }}>{d.location_name}</p>
                    {d.affected_area_km2 > 0 && (
                      <p style={{ margin: "0 0 4px", fontSize: "11px", color: "#38bdf8" }}>
                        Area: {d.affected_area_km2} km² | Est. Affected: {d.estimated_population || d.reported_population || 0}
                      </p>
                    )}
                    {d.description && <p style={{ fontSize: "12px", margin: 0, color: "#cbd5e1" }}>{d.description}</p>}
                  </div>
                </Popup>
              </Marker>
            </React.Fragment>
          );
        })}

        {/* 4. Hazard Markers (Real backend data) */}
        {hazards.map((h) => (
          <Marker key={h.id} position={[h.latitude, h.longitude]} icon={getHazardIcon(h)}>
            <Popup>
              <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                <span
                  style={{
                    background: h.status === "CONFIRMED" ? "#ef4444" : "#f59e0b",
                    color: h.status === "CONFIRMED" ? "#ffffff" : "#000000",
                    padding: "2px 6px",
                    borderRadius: "4px",
                    fontSize: "10px",
                    fontWeight: "bold",
                  }}
                >
                  {h.status}: {(h.hazard_type || "").replace("_", " ").toUpperCase()}
                </span>
                <div style={{ marginTop: "6px", color: "#cbd5e1" }}>
                  <p style={{ margin: "2px 0" }}>Confidence: {(h.confidence * 100).toFixed(1)}%</p>
                  <p style={{ margin: "2px 0", fontSize: "11px", color: "#94a3b8" }}>Source: {h.source}</p>
                  {h.affected_road_segment_id && (
                    <p style={{ margin: "2px 0", color: "#f87171", fontWeight: "bold" }}>
                      Affects Road: {h.affected_road_segment_id}
                    </p>
                  )}
                </div>
                {h.status === "UNCONFIRMED" && (
                  <div style={{ display: "flex", gap: "6px", marginTop: "8px" }}>
                    <button
                      style={{
                        background: "#10b981",
                        color: "white",
                        padding: "4px 8px",
                        borderRadius: "4px",
                        fontSize: "11px",
                        border: "none",
                        cursor: "pointer",
                      }}
                      onClick={() => onConfirmHazard && onConfirmHazard(h.id)}
                    >
                      Confirm
                    </button>
                    <button
                      style={{
                        background: "#ef4444",
                        color: "white",
                        padding: "4px 8px",
                        borderRadius: "4px",
                        fontSize: "11px",
                        border: "none",
                        cursor: "pointer",
                      }}
                      onClick={() => onRejectHazard && onRejectHazard(h.id)}
                    >
                      Reject
                    </button>
                  </div>
                )}
              </div>
            </Popup>
          </Marker>
        ))}

        {/* 5. Emergency Fleet Vehicles */}
        {vehicles.map((v) => (
          <Marker key={v.vehicle_id} position={[v.latitude, v.longitude]} icon={vehicleIcon}>
            <Popup>
              <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                <strong style={{ color: "#38bdf8" }}>{v.vehicle_name}</strong><br />
                <span style={{ color: "#94a3b8" }}>Type:</span> {v.vehicle_type} |{" "}
                <span style={{ color: "#94a3b8" }}>Capacity:</span> {v.capacity_tonnes}t<br />
                <span style={{ color: "#94a3b8" }}>Status:</span>{" "}
                <span style={{ color: v.availability === "AVAILABLE" ? "#34d399" : "#fbbf24", fontWeight: "bold" }}>
                  {v.availability}
                </span>{" "}
                | <span style={{ color: "#94a3b8" }}>Fuel:</span> {v.fuel_level}%
              </div>
            </Popup>
          </Marker>
        ))}

        {/* 6. Active Relief Missions */}
        {missions.map((m) => (
          <Marker key={m.mission_id} position={[m.destination_lat, m.destination_lng]} icon={missionIcon}>
            <Popup>
              <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                <span
                  style={{
                    background: "#10b981",
                    color: "white",
                    padding: "2px 6px",
                    borderRadius: "4px",
                    fontSize: "10px",
                    fontWeight: "bold",
                  }}
                >
                  MISSION DESTINATION
                </span>
                <h4 style={{ margin: "6px 0 2px", color: "#f8fafc" }}>{m.title}</h4>
                <p style={{ margin: 0, color: "#cbd5e1" }}>
                  Priority: <strong style={{ color: "#f59e0b" }}>{m.priority}</strong> | Status: {m.status}
                </p>
                <p style={{ fontSize: "11px", color: "#94a3b8", marginTop: "2px" }}>{m.destination_name}</p>
              </div>
            </Popup>
          </Marker>
        ))}
        {/* 7. Affected Area Polygon */}
        {affectedPolygon && affectedPolygon.length >= 3 && (
          <Polygon
            positions={affectedPolygon}
            pathOptions={{
              color: "#ef4444",
              fillColor: "#ef4444",
              fillOpacity: 0.25,
              weight: 2,
              dashArray: "4, 4"
            }}
          >
            <Popup>
              <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                <span style={{ background: "#ef4444", color: "#fff", padding: "2px 6px", borderRadius: "4px", fontSize: "10px", fontWeight: "bold" }}>
                  AFFECTED DISASTER ZONE
                </span>
                <p style={{ margin: "4px 0 0", color: "#cbd5e1", fontSize: "12px" }}>
                  High-risk impact boundary identified for relief operations.
                </p>
              </div>
            </Popup>
          </Polygon>
        )}

        {/* 8. Incident Marker */}
        {incidentLocation && (
          <Marker
            position={[
              incidentLocation.latitude || incidentLocation[0],
              incidentLocation.longitude || incidentLocation[1]
            ]}
            icon={createTacticalIcon({ color: "#ef4444", symbol: "🚨", isCritical: true, borderColor: "#ff6b6b" })}
          >
            <Popup>
              <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                <strong style={{ color: "#f87171" }}>INCIDENT LOCATION</strong>
                <p style={{ margin: "2px 0 0", color: "#cbd5e1" }}>
                  {incidentLocation.label || incidentLocation.name || "Target Incident Zone"}
                </p>
              </div>
            </Popup>
          </Marker>
        )}

        {/* 9. Volunteer Origin Location */}
        {volunteerLocation && (
          <Marker
            position={[
              volunteerLocation.latitude || volunteerLocation[0],
              volunteerLocation.longitude || volunteerLocation[1]
            ]}
            icon={createTacticalIcon({ color: "#06b6d4", symbol: "🏃", borderColor: "#67e8f9" })}
          >
            <Popup>
              <div style={{ fontSize: "13px", lineHeight: "1.5" }}>
                <strong style={{ color: "#38bdf8" }}>VOLUNTEER DISPATCH ORIGIN</strong>
                <p style={{ margin: "2px 0 0", color: "#cbd5e1" }}>
                  {volunteerLocation.name || "Volunteer Starting Location"}
                </p>
              </div>
            </Popup>
          </Marker>
        )}

        {/* Map Click Listener */}
        {onMapClick && <MapEvents onMapClick={onMapClick} />}
      </MapContainer>
    </div>
  );
}
