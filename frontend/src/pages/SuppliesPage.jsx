import React, { useState, useEffect } from "react";
import { Package, Plus, MapPin, Calendar, CheckCircle, AlertTriangle, X } from "lucide-react";
import { api } from "../services/api";

export default function SuppliesPage() {
  const [supplies, setSupplies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    item_type: "Water",
    name: "",
    quantity: 100,
    unit: "litres",
    warehouse_location: "",
    expiry_date: "",
    availability_status: "AVAILABLE"
  });

  useEffect(() => {
    loadSupplies();
  }, []);

  const loadSupplies = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getSupplies();
      setSupplies(res.data);
    } catch (e) {
      console.error(e);
      setError("Unable to load supplies. Retry.");
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.createSupply(form);
      setShowModal(false);
      setForm({
        item_type: "Water",
        name: "",
        quantity: 100,
        unit: "litres",
        warehouse_location: "",
        expiry_date: "",
        availability_status: "AVAILABLE"
      });
      loadSupplies();
    } catch (e) {
      alert("Error adding supply inventory item");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Package size={22} color="#f59e0b" /> Relief Cargo & Supply Depot Inventory
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
            Warehouses &bull; Stock levels, expiration dates, and mission allocation status
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={16} /> Ingest Supplies
        </button>
      </div>

      <div className="table-container card" style={{ padding: 0 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Supply ID</th>
              <th>Item Name</th>
              <th>Category</th>
              <th>Available Stock</th>
              <th>Storage Warehouse</th>
              <th>Expiry Horizon</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  Loading supplies...
                </td>
              </tr>
            ) : error ? (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "2.5rem", color: "#f87171" }}>
                  {error} <button className="btn btn-secondary" style={{ marginLeft: "0.5rem" }} onClick={loadSupplies}>Retry</button>
                </td>
              </tr>
            ) : supplies.length === 0 ? (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "2.5rem", color: "var(--text-muted)" }}>
                  No supplies available.
                </td>
              </tr>
            ) : (
              supplies.map(s => (
                <tr key={s.supply_id}>
                  <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "#60a5fa" }}>{s.supply_id}</td>
                  <td><strong>{s.name}</strong></td>
                  <td>
                    <span className="badge badge-neutral">{s.item_type}</span>
                  </td>
                  <td>
                    <strong style={{ fontSize: "0.95rem", color: s.quantity < 50 ? "#ef4444" : "inherit" }}>
                      {s.quantity} {s.unit}
                    </strong>
                  </td>
                  <td>{s.warehouse_location || "Unspecified"}</td>
                  <td style={{ fontSize: "0.8rem", color: "var(--text-secondary)" }}>
                    {s.expiry_date || "N/A"}
                  </td>
                  <td>
                    <span className={`badge ${s.availability_status === "AVAILABLE" ? "badge-safe" : "badge-warning"}`}>
                      {s.availability_status}
                    </span>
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
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700 }}>Ingest Cargo Supply</h3>
              <button onClick={() => setShowModal(false)}><X size={20} color="var(--text-muted)" /></button>
            </div>
            <form onSubmit={handleCreate}>
              <div className="form-group">
                <label className="form-label">Supply Category</label>
                <select className="form-select" value={form.item_type} onChange={e => setForm({ ...form, item_type: e.target.value })}>
                  <option value="Water">Water</option>
                  <option value="Food">Food</option>
                  <option value="Medicine">Medicine</option>
                  <option value="Emergency Kits">Emergency Kits</option>
                  <option value="Blankets">Blankets</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Item Description</label>
                <input required className="form-input" placeholder="e.g. Purified Water Cans 20L" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} />
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                <div className="form-group">
                  <label className="form-label">Quantity</label>
                  <input type="number" min="1" className="form-input" value={form.quantity} onChange={e => setForm({ ...form, quantity: parseInt(e.target.value) || 0 })} />
                </div>
                <div className="form-group">
                  <label className="form-label">Unit of Measure</label>
                  <input className="form-input" placeholder="e.g. litres, packs, kits" value={form.unit} onChange={e => setForm({ ...form, unit: e.target.value })} />
                </div>
              </div>
              <div className="form-group">
                <label className="form-label">Warehouse Depot Location</label>
                <input className="form-input" placeholder="e.g. Central Depot A" value={form.warehouse_location} onChange={e => setForm({ ...form, warehouse_location: e.target.value })} />
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Ingest Supply</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
