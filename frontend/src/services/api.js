import axios from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export const WS_BASE_URL = API_BASE_URL.replace(/^http/, "ws") + "/ws";

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 45000,
});

// Offline Queue Management
export const getOfflineQueue = () => {
  try {
    const raw = localStorage.getItem("offline_sync_queue");
    return raw ? JSON.parse(raw) : [];
  } catch (e) {
    return [];
  }
};

export const queueOfflineEvent = (entityType, entityId, action, payload) => {
  const queue = getOfflineQueue();
  const event = {
    device_id: "FIELD-TABLET-LOCAL",
    logical_timestamp: Date.now(),
    entity_type: entityType,
    entity_id: entityId,
    action: action,
    payload: payload,
  };
  queue.push(event);
  localStorage.setItem("offline_sync_queue", JSON.stringify(queue));
  return event;
};

export const clearOfflineQueue = () => {
  localStorage.removeItem("offline_sync_queue");
};

export const api = {
  // Disasters
  getDisasters: (params) => client.get("/api/disasters", { params }),
  getDisaster: (id) => client.get(`/api/disasters/${id}`),
  createDisaster: (data) => client.post("/api/disasters", data),
  updateDisaster: (id, data) => client.put(`/api/disasters/${id}`, data),
  deleteDisaster: (id) => client.delete(`/api/disasters/${id}`),

  // Hazards
  getHazards: (params) => client.get("/api/hazards", { params }),
  createHazard: (data) => client.post("/api/hazards", data),
  confirmHazard: (id, data) => client.put(`/api/hazards/${id}/confirm`, data),
  rejectHazard: (id, data) => client.put(`/api/hazards/${id}/reject`, data),

  // Roads
  getRoads: (params) => client.get("/api/roads", { params }),
  createRoad: (data) => client.post("/api/roads", data),
  updateRoadStatus: (id, data) => client.put(`/api/roads/${id}/status`, data),

  // Missions
  getMissions: (params) => client.get("/api/missions", { params }),
  getMission: (id) => client.get(`/api/missions/${id}`),
  createMission: (data) => client.post("/api/missions", data),
  updateMission: (id, data) => client.put(`/api/missions/${id}`, data),
  assignMission: (id, data) => client.post(`/api/missions/${id}/assign`, data),
  reassignMission: (id, data) => client.post(`/api/missions/${id}/reassign`, data),
  completeMission: (id) => client.post(`/api/missions/${id}/complete`),

  // Routes
  getRoutes: (params) => client.get("/api/routes", { params }),
  getRoute: (id) => client.get(`/api/routes/${id}`),
  generateRoute: (data) => client.post("/api/routes/generate", data),
  recalculateRoute: (missionId, reason) => client.post(`/api/routes/recalculate/${missionId}?reason=${encodeURIComponent(reason || "")}`),

  // Resources
  getVolunteers: (params) => client.get("/api/volunteers", { params }),
  createVolunteer: (data) => client.post("/api/volunteers", data),
  updateVolunteer: (id, data) => client.put(`/api/volunteers/${id}`, data),

  getVehicles: (params) => client.get("/api/vehicles", { params }),
  createVehicle: (data) => client.post("/api/vehicles", data),
  updateVehicle: (id, data) => client.put(`/api/vehicles/${id}`, data),

  getSupplies: (params) => client.get("/api/supplies", { params }),
  createSupply: (data) => client.post("/api/supplies", data),
  updateSupply: (id, data) => client.put(`/api/supplies/${id}`, data),

  // AI & MARL
  getDetectionStatus: () => client.get("/api/detection/status"),
  getDetectionSamples: () => client.get("/api/detection/samples"),
  runSampleDetection: (data) => client.post("/api/detection/run-sample", data),
  uploadDetectionImage: (formData) => client.post("/api/detection/image", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  }),
  convertToHazard: (data) => client.post("/api/detection/convert-to-hazard", data),
  getCoordinationStatus: () => client.get("/api/coordination/status"),
  getCoordinationRecommendation: (missionId, params) => client.post(`/api/coordination/recommend/${missionId}`, null, { params }),

  // Live Region & Real-World Feeds
  getRegionStatus: () => client.get("/api/live/region-status"),
  bootstrapRegion: (data) => client.post("/api/live/bootstrap-region", data, { timeout: 60000 }),
  syncExternalFeeds: (data) => client.post("/api/live/sync-external-feeds", data || {}, { timeout: 30000 }),
  resetCleanState: () => client.post("/api/live/reset-clean"),

  // Alerts & Audit
  getAlerts: (params) => client.get("/api/alerts", { params }),
  markAlertRead: (id) => client.put(`/api/alerts/${id}/read`),
  markAllAlertsRead: () => client.put("/api/alerts/mark-all-read"),
  getAuditLogs: (params) => client.get("/api/audit", { params }),

  // Sync
  getSyncStatus: () => client.get("/api/sync/status"),
  getSyncEvents: (params) => client.get("/api/sync/events", { params }),
  uploadSyncBatch: (data) => client.post("/api/sync", data),
  resolveConflict: (data) => client.post("/api/sync/resolve", data),

  // Analytics & Evaluation
  getAnalytics: () => client.get("/api/analytics"),
  getEvaluation: () => client.get("/api/evaluation"),

  // AI Emergency Incident Coordinator
  getActiveIncident: (sessionId) => client.get("/api/ai/incidents/active", { params: { session_id: sessionId } }),
  startNewIncident: (sessionId) => client.post("/api/ai/incidents/new", { session_id: sessionId }),
  chatIncident: (data) => client.post("/api/ai/incidents/chat", data, { timeout: 60000 }),
  analyzeIncident: (data) => client.post("/api/ai/incidents/analyze", data, { timeout: 60000 }),
  geocodeLocation: (data) => client.post("/api/ai/incidents/geocode", data),
  estimatePopulation: (data) => client.post("/api/ai/incidents/estimate-population", data),
  planResources: (data) => client.post("/api/ai/incidents/plan-resources", data),
  confirmIncident: (data) => client.post("/api/ai/incidents/confirm", data),
  getIncidentDraft: (id) => client.get(`/api/ai/incidents/${id}`),
  updateIncidentDraft: (id, data) => client.put(`/api/ai/incidents/${id}`, data),
  getIncidentConfigStatus: () => client.get("/api/ai/incidents/config-status"),

  // Volunteer Hazard-Aware Routing
  getVolunteerRoute: (data) => client.post("/api/routes/volunteer", data),
  dynamicReroute: (data) => client.post("/api/routes/reroute", data),
  validateRouteSafety: (data) => client.post("/api/routes/validate", data),
  assessHazardRoadImpact: (data) => client.post("/api/hazards/road-impact", data),
};

export default api;
