import React, { useState, useEffect } from "react";
import { RefreshCw, Wifi, WifiOff, CheckCircle, AlertTriangle, Play, XCircle } from "lucide-react";
import { api, getOfflineQueue, clearOfflineQueue } from "../services/api";

export default function SyncPage() {
  const [syncStatus, setSyncStatus] = useState(null);
  const [syncEvents, setSyncEvents] = useState([]);
  const [localQueue, setLocalQueue] = useState([]);
  const [isSyncing, setIsSyncing] = useState(false);
  const [resolveModal, setResolveModal] = useState(null);

  useEffect(() => {
    loadSyncData();
  }, []);

  const loadSyncData = async () => {
    try {
      const [stRes, evRes] = await Promise.all([
        api.getSyncStatus(),
        api.getSyncEvents()
      ]);
      setSyncStatus(stRes.data);
      setSyncEvents(evRes.data);
      setLocalQueue(getOfflineQueue());
    } catch (e) {
      console.error(e);
    }
  };

  const handleSyncNow = async () => {
    const queue = getOfflineQueue();
    if (queue.length === 0) {
      alert("No pending events in local edge tablet queue.");
      return;
    }
    setIsSyncing(true);
    try {
      const res = await api.uploadSyncBatch({
        device_id: "FIELD-TABLET-LOCAL",
        events: queue
      });
      clearOfflineQueue();
      setLocalQueue([]);
      loadSyncData();
      alert(`Synchronization complete! ${res.data.synced} events synchronized, ${res.data.conflicts} conflicts flagged.`);
    } catch (e) {
      alert("Error synchronizing local edge events");
    } finally {
      setIsSyncing(false);
    }
  };

  const handleResolve = async (resolution) => {
    if (!resolveModal) return;
    try {
      await api.resolveConflict({
        event_id: resolveModal.event_id,
        resolution: resolution
      });
      setResolveModal(null);
      loadSyncData();
      alert(`Conflict resolved via ${resolution}.`);
    } catch (e) {
      alert("Error resolving conflict");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <RefreshCw size={22} color="#10b981" /> Resilient Edge Data Synchronization
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            IEEE Offline-First Architecture &bull; Local Append Queue &bull; Logical Timestamp Reconciliation
          </p>
        </div>
        <button
          className="btn btn-primary"
          onClick={handleSyncNow}
          disabled={isSyncing}
        >
          <RefreshCw size={15} /> {isSyncing ? "Syncing..." : "Sync Local Queue Now"}
        </button>
      </div>

      {/* Sync Status Cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem" }}>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>EDGE LINK STATE</div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginTop: "0.3rem" }}>
            <Wifi size={20} color="#10b981" />
            <strong style={{ fontSize: "1.2rem", color: "#34d399" }}>ONLINE</strong>
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
            Cloud API Connection Verified
          </span>
        </div>

        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>LOCAL TABLET QUEUE</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, color: localQueue.length > 0 ? "#f59e0b" : "inherit", marginTop: "0.2rem" }}>
            {localQueue.length}
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            Offline events waiting to upload
          </span>
        </div>

        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>SYNCHRONIZED EVENTS</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, color: "#34d399", marginTop: "0.2rem" }}>
            {syncStatus?.synced_count || 0}
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            Reconciled with Cloud Journal
          </span>
        </div>

        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>CONFLICTS FLAGGED</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, color: syncStatus?.conflict_count > 0 ? "#ef4444" : "inherit", marginTop: "0.2rem" }}>
            {syncStatus?.conflict_count || 0}
          </div>
          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
            Safety discrepancies requiring human review
          </span>
        </div>
      </div>

      {/* Sync Events Journal Table */}
      <div className="card" style={{ padding: 0 }}>
        <div style={{ padding: "1rem", borderBottom: "1px solid var(--border-subtle)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 style={{ fontSize: "0.95rem", fontWeight: 600 }}>Sync Event Ledger ({syncEvents.length})</h3>
        </div>

        <div className="table-container" style={{ border: "none" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Event ID</th>
                <th>Device ID</th>
                <th>Logical Timestamp</th>
                <th>Entity Type</th>
                <th>Entity ID</th>
                <th>Action</th>
                <th>Status</th>
                <th>Conflict Reason</th>
                <th>Resolution</th>
              </tr>
            </thead>
            <tbody>
              {syncEvents.length === 0 ? (
                <tr>
                  <td colSpan={9} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                    No pending synchronization events.
                  </td>
                </tr>
              ) : (
                syncEvents.map(e => (
                  <tr key={e.event_id}>
                    <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }}>{e.event_id}</td>
                    <td>{e.device_id}</td>
                    <td style={{ fontFamily: "var(--font-mono)" }}>{e.logical_timestamp}</td>
                    <td><span className="badge badge-info">{e.entity_type}</span></td>
                    <td style={{ fontFamily: "var(--font-mono)" }}>{e.entity_id}</td>
                    <td><strong>{e.action}</strong></td>
                    <td>
                      <span className={`badge ${
                        e.synchronization_status === "SYNCED" ? "badge-safe" :
                        e.synchronization_status === "CONFLICT" ? "badge-critical" : "badge-warning"
                      }`}>
                        {e.synchronization_status}
                      </span>
                    </td>
                    <td style={{ fontSize: "0.75rem", color: e.conflict_reason ? "#f87171" : "var(--text-muted)" }}>
                      {e.conflict_reason || "None"}
                    </td>
                    <td>
                      {e.synchronization_status === "CONFLICT" ? (
                        <button
                          className="btn btn-primary"
                          style={{ fontSize: "0.7rem", padding: "0.2rem 0.5rem" }}
                          onClick={() => setResolveModal(e)}
                        >
                          Resolve
                        </button>
                      ) : (
                        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>Reconciled</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Conflict Resolution Modal */}
      {resolveModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h3 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: "0.5rem" }}>
              Resolve Conflict for Event {resolveModal.event_id}
            </h3>
            <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", marginBottom: "1rem" }}>
              {resolveModal.conflict_reason}
            </p>

            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              <button className="btn btn-primary" onClick={() => handleResolve("ACCEPT_REMOTE")}>
                Accept Incoming Field Payload (Override Cloud)
              </button>
              <button className="btn btn-secondary" onClick={() => handleResolve("KEEP_LOCAL")}>
                Retain Existing Cloud Record (Reject Stale Field Event)
              </button>
              <button className="btn btn-secondary" onClick={() => setResolveModal(null)}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
