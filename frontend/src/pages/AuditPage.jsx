import React, { useState, useEffect } from "react";
import { FileText, Search, Shield, Clock } from "lucide-react";
import { api } from "../services/api";

export default function AuditPage() {
  const [records, setRecords] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");

  useEffect(() => {
    loadAudit();
  }, []);

  const loadAudit = async () => {
    try {
      const res = await api.getAuditLogs();
      setRecords(res.data);
    } catch (e) {
      console.error(e);
    }
  };

  const filtered = records.filter(r =>
    r.action.toLowerCase().includes(searchTerm.toLowerCase()) ||
    r.entity_type.toLowerCase().includes(searchTerm.toLowerCase()) ||
    r.actor.toLowerCase().includes(searchTerm.toLowerCase()) ||
    r.justification?.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <FileText size={22} color="#3b82f6" /> System Audit & Decision Log
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Immutable Operational Ledger &bull; Tracing Operator Overrides, Route Changes, and Hazard Confirmations
          </p>
        </div>
        <div style={{ width: "240px" }}>
          <input
            className="form-input"
            placeholder="Search audit records..."
            value={searchTerm}
            onChange={e => setSearchTerm(e.target.value)}
          />
        </div>
      </div>

      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Timestamp (UTC)</th>
              <th>Actor</th>
              <th>Action Executed</th>
              <th>Target Entity</th>
              <th>Old State &rarr; New State</th>
              <th>Justification</th>
            </tr>
          </thead>
          <tbody>
            {records.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No audit records recorded yet.
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No audit records matching search filter.
                </td>
              </tr>
            ) : (
              filtered.map(r => (
                <tr key={r.record_id}>
                  <td style={{ fontFamily: "var(--font-mono)", fontSize: "0.75rem", whiteSpace: "nowrap" }}>
                    {new Date(r.timestamp).toLocaleString()}
                  </td>
                  <td><strong>{r.actor}</strong></td>
                  <td>
                    <span className="badge badge-info">{r.action}</span>
                  </td>
                  <td>
                    <span style={{ fontFamily: "var(--font-mono)", fontSize: "0.8rem" }}>
                      {r.entity_type} ({r.entity_id})
                    </span>
                  </td>
                  <td style={{ fontSize: "0.75rem", fontFamily: "var(--font-mono)", maxWidth: "260px", overflow: "hidden", textOverflow: "ellipsis" }}>
                    <div style={{ color: "var(--text-muted)" }}>Old: {JSON.stringify(r.old_state)}</div>
                    <div style={{ color: "#34d399" }}>New: {JSON.stringify(r.new_state)}</div>
                  </td>
                  <td style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
                    {r.justification || "-"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
