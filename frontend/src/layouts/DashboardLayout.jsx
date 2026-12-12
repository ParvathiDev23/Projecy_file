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
  Sparkles
} from "lucide-react";
import { api, getOfflineQueue } from "../services/api";

export default function DashboardLayout() {
  const [unreadAlerts, setUnreadAlerts] = useState(0);
  const [isOfflineMode, setIsOfflineMode] = useState(false);
  const [offlineCount, setOfflineCount] = useState(0);
  const navigate = useNavigate();

  useEffect(() => {
    fetchAlerts();
    const interval = setInterval(fetchAlerts, 10000);
    return () => clearInterval(interval);
  }, []);

  const fetchAlerts = async () => {
    try {
      const res = await api.getAlerts({ is_read: false });
      setUnreadAlerts(res.data.length);
      setOfflineCount(getOfflineQueue().length);
    } catch (e) {
      // Backend may be offline or loading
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
    { to: "/volunteers", label: "Volunteers", icon: Users },
    { to: "/vehicles", label: "Vehicles & Fleet", icon: Truck },
    { to: "/supplies", label: "Supplies Inventory", icon: Package },
    { to: "/detection", label: "AI Hazard Detection", icon: Camera },
    { to: "/alerts", label: "Alerts", icon: Bell, badge: unreadAlerts },
    { to: "/sync", label: "Synchronization", icon: RefreshCw, badge: offlineCount > 0 ? offlineCount : null },
    { to: "/field", label: "Volunteer Field App", icon: Smartphone },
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
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                background: isOfflineMode ? "#f59e0b" : "#10b981",
                boxShadow: isOfflineMode ? "0 0 8px #f59e0b" : "0 0 8px #10b981",
              }}
            ></span>
            <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)", fontWeight: 600, letterSpacing: "0.03em" }}>
              {isOfflineMode ? "OFFLINE SIMULATION ACTIVE" : "COMMAND CENTRE ONLINE"}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <button
              className="btn btn-secondary"
              style={{ fontSize: "0.75rem", padding: "0.35rem 0.75rem" }}
              onClick={() => {
                const next = !isOfflineMode;
                setIsOfflineMode(next);
                localStorage.setItem("simulate_offline", next ? "true" : "false");
              }}
            >
              {isOfflineMode ? <WifiOff size={14} color="#f59e0b" /> : <Wifi size={14} color="#10b981" />}
              {isOfflineMode ? "Simulating Offline" : "Network Online"}
            </button>

            <button
              className="btn btn-primary"
              style={{ fontSize: "0.75rem", padding: "0.35rem 0.75rem" }}
              onClick={() => navigate("/field")}
            >
              <Smartphone size={14} />
              Open Field App
            </button>
          </div>
        </header>

        <main className="page-container">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
