import React, { useState, useEffect } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  MapPin,
  AlertTriangle,
  Flame,
  Truck,
  Users,
  Package,
  Route,
  Camera,
  Bell,
  RefreshCw,
  Smartphone,
  ShieldAlert,
  Wifi,
  WifiOff,
  Sparkles,
  Bot,
  BarChart3,
  FileText,
  Settings,
  Globe,
  CloudRain,
  Loader2
} from "lucide-react";
import { api, getOfflineQueue, WS_BASE_URL } from "../services/api";

export default function DashboardLayout() {
  const [unreadAlerts, setUnreadAlerts] = useState(0);
  const [isOfflineMode, setIsOfflineMode] = useState(
    () => localStorage.getItem("simulate_offline") === "true"
  );
  const [offlineCount, setOfflineCount] = useState(0);
  const [regionStatus, setRegionStatus] = useState(null);
  const [cityInput, setCityInput] = useState("");
  const [loadingRegion, setLoadingRegion] = useState(false);
  const [syncingFeeds, setSyncingFeeds] = useState(false);
  const [statusNotice, setStatusNotice] = useState("");
  const navigate = useNavigate();

  const fetchLayoutStatus = async () => {
    try {
      const [alRes, regRes] = await Promise.all([
        api.getAlerts({ is_read: false }),
        api.getRegionStatus()
      ]);
      setUnreadAlerts(alRes.data.length);
      setOfflineCount(getOfflineQueue().length);
      setRegionStatus(regRes.data);
    } catch (e) {
      // Backend may be offline or loading
    }
  };

  useEffect(() => {
    fetchLayoutStatus();
    const interval = setInterval(() => {
      if (document.visibilityState === "visible") {
        fetchLayoutStatus();
      }
    }, 10000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (isOfflineMode) return undefined;
    let ws = null;
    let reconnectTimer = null;
    let unmounted = false;

    const connectWs = () => {
      if (unmounted) return;
      try {
        ws = new WebSocket(WS_BASE_URL);
        ws.onmessage = (evt) => {
          try {
            const parsed = JSON.parse(evt.data);
            if (parsed?.type && parsed.type !== "PONG") {
              fetchLayoutStatus();
              window.dispatchEvent(new CustomEvent("disaster-live-update", { detail: parsed }));
            }
          } catch (err) {
            // ignore non-JSON frame
          }
        };
        ws.onclose = () => {
          if (!unmounted) {
            reconnectTimer = setTimeout(connectWs, 4000);
          }
        };
      } catch (e) {
        // ignore ws construction failure
      }
    };

    connectWs();
    const onLiveEvent = () => fetchLayoutStatus();
    window.addEventListener("disaster-live-update", onLiveEvent);
    return () => {
      unmounted = true;
      window.removeEventListener("disaster-live-update", onLiveEvent);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, [isOfflineMode]);

  const handleLoadCity = async (e) => {
    e.preventDefault();
    const targetCity = cityInput.trim() || regionStatus?.city_name || "Coimbatore, India";
    setLoadingRegion(true);
    setStatusNotice(`Loading OSM streets & live feeds for ${targetCity}...`);
    try {
      const res = await api.bootstrapRegion({ city: targetCity, include_operational_scenario: true, sync_feeds: true });
      setCityInput("");
      await fetchLayoutStatus();
      window.dispatchEvent(new CustomEvent("disaster-live-update", { detail: { type: "REGION_UPDATED", payload: res.data } }));
      setStatusNotice(`Loaded ${res.data.road_segments_loaded} OSM roads for ${res.data.city.split(",")[0]}`);
      setTimeout(() => setStatusNotice(""), 5000);
    } catch (err) {
      alert("Could not load city data: " + (err.response?.data?.detail || err.message));
      setStatusNotice("");
    } finally {
      setLoadingRegion(false);
    }
  };

  const handleSyncFeeds = async () => {
    setSyncingFeeds(true);
    try {
      const res = await api.syncExternalFeeds({ include_usgs: true, include_gdacs: true });
      await fetchLayoutStatus();
      window.dispatchEvent(new CustomEvent("disaster-live-update", { detail: { type: "FEEDS_SYNCED", payload: res.data } }));
      const ing = res.data.ingested || {};
      setStatusNotice(`Synced live feeds: ${ing.usgs || 0} USGS, ${ing.gdacs || 0} GDACS`);
      setTimeout(() => setStatusNotice(""), 5000);
    } catch (err) {
      alert("Error syncing external feeds: " + (err.response?.data?.detail || err.message));
    } finally {
      setSyncingFeeds(false);
    }
  };

  const navItems = [
    { to: "/", label: "Dashboard", icon: LayoutDashboard },
    { to: "/coordinator", label: "AI Incident Coordinator", icon: Sparkles },
    { to: "/map", label: "Live Map", icon: MapPin },
    { to: "/disasters", label: "Disasters", icon: Flame },
    { to: "/hazards", label: "Hazards", icon: AlertTriangle },
    { to: "/missions", label: "Relief Missions", icon: ShieldAlert },
    { to: "/routes", label: "Routing & Dynamic Recalc", icon: Route },
    { to: "/coordination", label: "MARL Coordination", icon: Bot },
    { to: "/volunteers", label: "Volunteers", icon: Users },
    { to: "/vehicles", label: "Vehicles & Fleet", icon: Truck },
    { to: "/supplies", label: "Supplies Inventory", icon: Package },
    { to: "/detection", label: "AI Hazard Detection", icon: Camera },
    { to: "/alerts", label: "Alerts", icon: Bell, badge: unreadAlerts },
    { to: "/sync", label: "Synchronization", icon: RefreshCw, badge: offlineCount > 0 ? offlineCount : null },
    { to: "/analytics", label: "Analytics & Eval", icon: BarChart3 },
    { to: "/audit", label: "Audit Ledger", icon: FileText },
    { to: "/field", label: "Volunteer Field App", icon: Smartphone },
    { to: "/settings", label: "Settings", icon: Settings },
  ];

  return (
    <div className="app-container">
      {/* Sidebar */}
      <aside className="sidebar">
        <Link
          to="/"
          className="sidebar-header"
          style={{
            textDecoration: "none",
            display: "flex",
            alignItems: "center",
            gap: "0.75rem",
            cursor: "pointer",
            transition: "all 0.25s ease",
            userSelect: "none"
          }}
          title="Return to Home Dashboard"
        >
          <img
            src="/assets/logo.png"
            alt="AI Disaster Relief logo"
            className="sidebar-logo"
            style={{
              width: 48,
              height: 48,
              objectFit: "contain",
              borderRadius: "50%",
              flexShrink: 0
            }}
          />
          <div className="sidebar-brand-text">
            <div
              className="sidebar-brand-title"
              style={{
                fontSize: "0.88rem",
                fontWeight: 700,
                letterSpacing: "-0.01em",
                color: "var(--text-primary)",
                transition: "color 0.2s ease"
              }}
            >
              AI Disaster Relief
            </div>
            <div style={{ fontSize: "0.68rem", color: "var(--text-muted)" }}>Autonomous Routing System</div>
          </div>
        </Link>

        <nav className="sidebar-nav">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              >
                <Icon size={18} />
                <span style={{ flex: 1 }}>{item.label}</span>
                {item.badge ? (
                  <span style={{ background: "var(--accent-red)", color: "white", fontSize: "0.7rem", padding: "0.1rem 0.45rem", borderRadius: 10, fontWeight: 700 }}>
                    {item.badge}
                  </span>
                ) : null}
              </NavLink>
            );
          })}
        </nav>
      </aside>

      {/* Main Content Area */}
      <div className="main-content">
        <header className="topbar" style={{ flexWrap: "wrap", gap: "0.75rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <span
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: "50%",
                  background: isOfflineMode ? "#f59e0b" : "#10b981",
                  boxShadow: isOfflineMode ? "0 0 8px #f59e0b" : "0 0 8px #10b981",
                }}
              ></span>
              <span style={{ fontSize: "0.8rem", color: "var(--text-secondary)", fontWeight: 600, letterSpacing: "0.03em" }}>
                {isOfflineMode ? "OFFLINE SIM" : "LIVE"}
              </span>
            </div>

            {regionStatus && (
              <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.75rem", background: "rgba(0, 191, 255, 0.08)", border: "1px solid var(--border-subtle)", padding: "0.25rem 0.6rem", borderRadius: "9999px" }}>
                <Globe size={13} color="#00BFFF" />
                <strong style={{ color: "var(--text-primary)" }}>{regionStatus.city_name.split(",")[0]}</strong>
                <span style={{ color: "var(--text-muted)" }}>({regionStatus.counts?.roads || 0} roads)</span>
                {regionStatus.weather?.temperature_c !== null && regionStatus.weather?.temperature_c !== undefined && (
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem", color: regionStatus.weather.flood_risk_level === "CRITICAL" ? "#f87171" : "#34d399", marginLeft: "0.25rem" }}>
                    <CloudRain size={12} /> {regionStatus.weather.temperature_c}°C &bull; {regionStatus.weather.precipitation_mm}mm ({regionStatus.weather.flood_risk_level})
                  </span>
                )}
              </div>
            )}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
            <form onSubmit={handleLoadCity} aria-label="Switch active city region" style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
              <label htmlFor="topbar-city-switch" className="visually-hidden">Switch operational city</label>
              <input
                id="topbar-city-switch"
                name="city"
                type="text"
                className="form-input"
                placeholder="Switch city (e.g. Chennai, Mumbai)..."
                value={cityInput}
                onChange={(e) => setCityInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && e.nativeEvent?.isComposing) e.preventDefault();
                }}
                style={{ width: "210px", fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}
              />
              <button
                type="submit"
                className="btn btn-secondary"
                disabled={loadingRegion}
                style={{ fontSize: "0.75rem", padding: "0.3rem 0.65rem" }}
              >
                {loadingRegion ? <Loader2 size={13} className="spin" /> : <Globe size={13} />}
                {loadingRegion ? "Loading..." : "Load City"}
              </button>
            </form>

            <button
              type="button"
              className="btn btn-secondary"
              style={{ fontSize: "0.75rem", padding: "0.3rem 0.65rem" }}
              onClick={handleSyncFeeds}
              disabled={syncingFeeds}
              title="Sync real-time USGS earthquakes, GDACS alerts, and Open-Meteo weather"
            >
              <RefreshCw size={13} className={syncingFeeds ? "spin" : ""} color="#00E5FF" />
              {syncingFeeds ? "Syncing..." : "Live Feeds"}
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              style={{ fontSize: "0.75rem", padding: "0.3rem 0.65rem" }}
              onClick={() => {
                const next = !isOfflineMode;
                setIsOfflineMode(next);
                localStorage.setItem("simulate_offline", next ? "true" : "false");
              }}
            >
              {isOfflineMode ? <WifiOff size={13} color="#f59e0b" /> : <Wifi size={13} color="#10b981" />}
              {isOfflineMode ? "Offline" : "Online"}
            </button>

            <button
              type="button"
              className="btn btn-primary"
              style={{ fontSize: "0.75rem", padding: "0.3rem 0.65rem" }}
              onClick={() => navigate("/field")}
            >
              <Smartphone size={13} />
              Field App
            </button>
          </div>
          {statusNotice && (
            <div role="status" aria-live="polite" style={{ width: "100%", fontSize: "0.75rem", color: "#34d399" }}>
              {statusNotice}
            </div>
          )}
        </header>

        <main className="page-container">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
