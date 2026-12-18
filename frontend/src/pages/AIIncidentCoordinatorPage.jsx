import React, { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bot,
  Send,
  Sparkles,
  MapPin,
  Flame,
  AlertTriangle,
  Users,
  Truck,
  Package,
  CheckCircle,
  Edit3,
  Layers,
  ShieldAlert,
  ArrowRight,
  RefreshCw,
  X,
  Compass,
  CornerDownLeft,
  PlusCircle,
  Check
} from "lucide-react";
import { api } from "../services/api";
import DisasterMap from "../components/DisasterMap";

export default function AIIncidentCoordinatorPage() {
  const navigate = useNavigate();

  // Chat & Draft State (Zero sample content)
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [draftId, setDraftId] = useState(null);
  const [draftData, setDraftData] = useState(null);
  const [currentStep, setCurrentStep] = useState("district");
  const [currentOptions, setCurrentOptions] = useState([]);
  const [isBackendMultiSelect, setIsBackendMultiSelect] = useState(false);
  const [selectedMultiOptions, setSelectedMultiOptions] = useState([]);
  const [multiSelectError, setMultiSelectError] = useState("");
  const [progress, setProgress] = useState({});
  const [readyForPreview, setReadyForPreview] = useState(false);
  const [inventoryComparison, setInventoryComparison] = useState(null);
  const [clarificationQuestions, setClarificationQuestions] = useState([]);
  const [roads, setRoads] = useState([]);
  const [hazards, setHazards] = useState([]);
  const [showEditModal, setShowEditModal] = useState(false);
  const [editForm, setEditForm] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [confirmationResult, setConfirmationResult] = useState(null);
  const [backendConfigError, setBackendConfigError] = useState(null);

  const messagesEndRef = useRef(null);

  useEffect(() => {
    loadMapData();
    loadActiveIncidentDraft();
    const onLive = () => loadMapData();
    window.addEventListener("disaster-live-update", onLive);
    return () => window.removeEventListener("disaster-live-update", onLive);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const loadMapData = async () => {
    try {
      const [rdRes, hzRes] = await Promise.all([api.getRoads(), api.getHazards()]);
      setRoads(rdRes.data || []);
      setHazards(hzRes.data || []);
    } catch (e) {
      console.error("Error loading map assets:", e);
    }
  };

  const loadActiveIncidentDraft = async () => {
    try {
      const res = await api.getActiveIncident("operator_session");
      const data = res.data;
      if (data.draft_id) setDraftId(data.draft_id);
      if (data.conversation_history && data.conversation_history.length > 0) {
        setMessages(data.conversation_history);
      } else {
        setMessages([
          {
            role: "assistant",
            content: "Which district did the disaster happen in?",
            timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          },
        ]);
      }
      if (data.draft_data) {
        setDraftData(data.draft_data);
        setEditForm(JSON.parse(JSON.stringify(data.draft_data)));
      }
      if (data.current_step) setCurrentStep(data.current_step);
      if (data.options) setCurrentOptions(data.options);
      if (data.multi_select !== undefined) setIsBackendMultiSelect(data.multi_select);
      if (data.progress) setProgress(data.progress);
      if (data.ready_for_preview !== undefined) setReadyForPreview(data.ready_for_preview);
      if (data.draft_data?.inventory_comparison) {
        setInventoryComparison(data.draft_data.inventory_comparison);
      }
      if (data.backend_config_error) {
        setBackendConfigError(data.backend_config_error);
      }
    } catch (e) {
      console.error("Error loading active draft:", e);
      // Fallback: mandatory initial question with zero sample data
      setMessages([
        {
          role: "assistant",
          content: "Which district did the disaster happen in?",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    }
  };

  const handleStartNewIncident = async () => {
    if (messages.length > 1) {
      const ok = window.confirm(
        "Start a new incident intake? The current in-progress draft will be archived."
      );
      if (!ok) return;
    }

    setLoading(true);
    try {
      const res = await api.startNewIncident("operator_session");
      const data = res.data;
      setDraftId(data.draft_id);
      setMessages(data.conversation_history || [
        {
          role: "assistant",
          content: "Which district did the disaster happen in?",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
      setDraftData(data.draft_data || null);
      setEditForm(null);
      setCurrentStep(data.current_step || "district");
      setCurrentOptions(data.options || []);
      setIsBackendMultiSelect(false);
      setSelectedMultiOptions([]);
      setMultiSelectError("");
      setProgress(data.progress || {});
      setReadyForPreview(false);
      setInventoryComparison(null);
      setConfirmationResult(null);
      setInputMessage("");
      if (data.backend_config_error) {
        setBackendConfigError(data.backend_config_error);
      }
    } catch (e) {
      console.error("Error starting new incident:", e);
      alert("Failed to initialize new incident draft.");
    } finally {
      setLoading(false);
    }
  };

  const handleSendMessage = async (textToSend, extraPayload = {}) => {
    const msg = textToSend || inputMessage;
    if (!msg || !msg.trim()) return;

    const userMsg = {
      role: "user",
      content: msg.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInputMessage("");
    setSelectedMultiOptions([]);
    setMultiSelectError("");
    setLoading(true);

    try {
      const res = await api.chatIncident({
        session_id: "operator_session",
        message: msg.trim(),
        draft_id: draftId,
        ...(extraPayload || {}),
      });

      const data = res.data;
      if (data.draft_id) setDraftId(data.draft_id);
      if (data.draft_data) {
        setDraftData(data.draft_data);
        setEditForm(JSON.parse(JSON.stringify(data.draft_data)));
      }
      if (data.current_step) setCurrentStep(data.current_step);
      if (data.options) setCurrentOptions(data.options);
      if (data.multi_select !== undefined) setIsBackendMultiSelect(data.multi_select);
      if (data.progress) setProgress(data.progress);
      if (data.ready_for_preview !== undefined) setReadyForPreview(data.ready_for_preview);
      if (data.inventory_comparison) setInventoryComparison(data.inventory_comparison);
      if (data.clarification_questions) setClarificationQuestions(data.clarification_questions);
      if (data.backend_config_error) {
        setBackendConfigError(data.backend_config_error);
      }

      const botMsg = {
        role: "assistant",
        content: data.bot_reply || "Incident information updated.",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch (err) {
      console.error("Incident chat error:", err);
      let detailMsg =
        err.response?.data?.detail ||
        err.response?.data?.message;

      if (!detailMsg) {
        if (err.code === "ECONNABORTED" || err.message?.toLowerCase().includes("timeout")) {
          detailMsg = "LLM connection timed out waiting for AI response. Please retry.";
        } else if (err.message) {
          detailMsg = `LLM connection failed: ${err.message}`;
        } else {
          detailMsg = "LLM connection failed: unable to reach FastAPI backend.";
        }
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `⚠️ Backend Error: ${detailMsg}`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmAndCreate = async () => {
    if (!draftData || !draftData.incident?.latitude) {
      alert("Cannot create disaster without confirmed coordinates.");
      return;
    }

    setConfirming(true);
    try {
      const res = await api.confirmIncident({
        draft_id: draftId,
        incident: draftData.incident,
        hazards: draftData.hazards || [],
        mission: draftData.mission || {},
        resource_requirements: draftData.resource_requirements || {},
      });

      setConfirmationResult(res.data);
    } catch (err) {
      alert("Error confirming incident: " + (err.response?.data?.detail || err.message));
    } finally {
      setConfirming(false);
    }
  };

  const handleSaveEdit = async () => {
    if (!editForm) return;
    try {
      setDraftData(editForm);
      if (draftId) {
        await api.updateIncidentDraft(draftId, { draft_data: editForm });
      }
      setShowEditModal(false);
    } catch (e) {
      alert("Error saving edits");
    }
  };

  const isEmergencySupportQuestion = () => {
    if (isBackendMultiSelect) return true;
    if (currentStep === "immediate_assistance" || currentStep === "emergency_support") return true;

    // Direct check on options list: if current options include 2+ emergency support items
    if (currentOptions && currentOptions.length > 0) {
      const optsLower = currentOptions.map((o) => (typeof o === "string" ? o.toLowerCase().trim() : ""));
      const emergencyKeywords = ["food", "drinking water", "water", "shelter", "medical", "evacuation"];
      const matched = emergencyKeywords.filter((k) => optsLower.includes(k));
      if (matched.length >= 2) {
        return true;
      }
    }

    // Check latest assistant message in conversation history
    const assistantMsgs = (messages || []).filter((m) => m.role === "assistant");
    const lastMsg = assistantMsgs.length > 0 ? assistantMsgs[assistantMsgs.length - 1] : null;
    if (lastMsg) {
      const content = (lastMsg.content || "").toLowerCase();
      if (
        content.includes("what emergency support is needed immediately") ||
        content.includes("emergency support is needed") ||
        content.includes("what immediate assistance is needed") ||
        content.includes("what emergency support") ||
        content.includes("emergency assistance & support") ||
        content.includes("support is needed immediately") ||
        content.includes("அவசர உதவி") ||
        content.includes("emergency support")
      ) {
        return true;
      }
    }

    return false;
  };

  const isMultiSelect = isEmergencySupportQuestion();

  const handleToggleOption = (opt) => {
    setMultiSelectError("");
    setSelectedMultiOptions((prev) => {
      if (prev.includes(opt)) {
        return prev.filter((item) => item !== opt);
      } else {
        return [...prev, opt];
      }
    });
  };

  const handleContinueMultiSelect = () => {
    if (!selectedMultiOptions || selectedMultiOptions.length === 0) {
      setMultiSelectError("Please select at least one option.");
      return;
    }
    setMultiSelectError("");
    const combinedText = selectedMultiOptions.join(", ");
    const OPTION_KEY_MAP = {
      "Food": "food",
      "Drinking water": "drinking_water",
      "Drinking Water": "drinking_water",
      "Shelter": "shelter",
      "Medical": "medical",
      "Evacuation": "evacuation",
      "Rescue": "rescue",
      "Medical support": "medical",
      "Boats": "boats",
    };
    const emergencySupportList = selectedMultiOptions.map(
      (opt) => OPTION_KEY_MAP[opt] || opt.toLowerCase().replace(/\s+/g, "_")
    );

    setSelectedMultiOptions([]);
    handleSendMessage(combinedText, { emergency_support: emergencySupportList });
  };

  const incident = draftData?.incident || {};
  const mission = draftData?.mission || {};
  const reqs = draftData?.resource_requirements || {};
  const invComp = draftData?.inventory_comparison || inventoryComparison?.inventory_comparison || {};
  const isShortage = draftData?.shortage_detected || inventoryComparison?.shortage_detected;

  // Stages for the progress indicator
  const progressStages = [
    { key: "district", label: "District" },
    { key: "town", label: "Town" },
    { key: "disaster", label: "Disaster" },
    { key: "location", label: "Location" },
    { key: "impact", label: "Impact" },
    { key: "hazards", label: "Hazards" },
    { key: "resources", label: "Resources" },
    { key: "mission", label: "Mission" },
    { key: "routing", label: "Routing" },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1rem", height: "calc(100vh - 120px)" }}>
      {/* Top Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: "1.35rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <Bot size={24} color="#00E5FF" /> AI Emergency Incident Coordinator
            {backendConfigError && (
              <span
                title={backendConfigError}
                style={{
                  fontSize: "0.72rem",
                  fontWeight: 500,
                  padding: "0.2rem 0.55rem",
                  borderRadius: "9999px",
                  background: backendConfigError.startsWith("Note:") ? "rgba(34, 197, 94, 0.12)" : "rgba(234, 179, 8, 0.12)",
                  color: backendConfigError.startsWith("Note:") ? "#4ade80" : "#facc15",
                  border: backendConfigError.startsWith("Note:") ? "1px solid rgba(34, 197, 94, 0.3)" : "1px solid rgba(234, 179, 8, 0.3)",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "0.3rem",
                  maxWidth: "420px",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                <AlertTriangle size={12} /> {backendConfigError.split(":")[0]}
              </span>
            )}
          </h1>
          <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)", margin: 0 }}>
            Dynamic Conversational Intake &bull; Polygon Impact &bull; Population Estimation &bull; Autonomous Hazard-Aware Routing
          </p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          {/* New Incident Button */}
          <button
            className="btn btn-secondary"
            onClick={handleStartNewIncident}
            style={{
              display: "flex",
              alignItems: "center",
              gap: "0.4rem",
              borderColor: "rgba(0, 229, 255, 0.4)",
              color: "#00E5FF",
            }}
          >
            <PlusCircle size={15} /> + New Incident
          </button>

          {readyForPreview && (
            <>
              <button className="btn btn-secondary" onClick={() => setShowEditModal(true)}>
                <Edit3 size={15} /> Edit Plan
              </button>
              <button
                className="btn btn-primary"
                onClick={handleConfirmAndCreate}
                disabled={confirming}
                style={{
                  background: "linear-gradient(135deg, #0284c7 0%, #0369a1 100%)",
                  boxShadow: "0 0 14px rgba(2, 132, 199, 0.4)",
                }}
              >
                {confirming ? <RefreshCw className="spin" size={15} /> : <CheckCircle size={15} />}
                {confirming ? "Deploying..." : "Confirm & Create"}
              </button>
            </>
          )}
        </div>
      </div>

      {/* Progress Indicator */}
      <div
        className="card"
        style={{
          padding: "0.45rem 0.9rem",
          display: "flex",
          alignItems: "center",
          gap: "0.5rem",
          overflowX: "auto",
          fontSize: "0.75rem",
          border: "1px solid var(--border-subtle)",
          background: "rgba(10, 22, 40, 0.6)",
        }}
      >
        <span style={{ fontWeight: 700, color: "var(--text-muted)", letterSpacing: "0.05em", fontSize: "0.7rem", marginRight: "0.5rem" }}>
          INCIDENT INTAKE:
        </span>
        {progressStages.map((stg, idx) => {
          const isDone = Boolean(progress[stg.key]);
          const isCurrent = !isDone && (idx === 0 || Boolean(progress[progressStages[idx - 1]?.key]));
          return (
            <div
              key={stg.key}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "0.3rem",
                color: isDone ? "#10b981" : isCurrent ? "#00E5FF" : "var(--text-muted)",
                fontWeight: isDone || isCurrent ? 600 : 400,
                whiteSpace: "nowrap",
              }}
            >
              {isDone ? (
                <Check size={13} color="#10b981" />
              ) : isCurrent ? (
                <span style={{ color: "#00E5FF" }}>&rarr;</span>
              ) : (
                <span style={{ opacity: 0.4 }}>&bull;</span>
              )}
              <span>{stg.label}</span>
              {idx < progressStages.length - 1 && (
                <span style={{ color: "rgba(255,255,255,0.1)", margin: "0 0.2rem" }}>|</span>
              )}
            </div>
          );
        })}
      </div>

      {/* Main Grid: Left Chatbot | Right Map & Plan */}
      <div style={{ display: "grid", gridTemplateColumns: "420px 1fr", gap: "1.25rem", flex: 1, minHeight: 0 }}>
        {/* Left Column: Natural Language Chatbot */}
        <div
          className="card"
          style={{
            display: "flex",
            flexDirection: "column",
            height: "100%",
            padding: 0,
            overflow: "hidden",
            border: "1px solid var(--border-default)",
            background: "rgba(10, 22, 40, 0.75)",
            backdropFilter: "blur(12px)",
          }}
        >
          {/* Chatbot Header */}
          <div
            style={{
              padding: "0.75rem 1rem",
              borderBottom: "1px solid var(--border-subtle)",
              background: "rgba(15, 23, 42, 0.6)",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#10b981", boxShadow: "0 0 6px #10b981" }}></span>
              <strong style={{ fontSize: "0.85rem", color: "var(--text-primary)" }}>AI Incident Intake</strong>
            </div>
            <span style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>EN / தமிழ் / Thanglish</span>
          </div>

          {/* Message Thread */}
          <div style={{ flex: 1, overflowY: "auto", padding: "1rem", display: "flex", flexDirection: "column", gap: "0.85rem" }}>
            {messages.map((m, idx) => {
              const isBot = m.role === "assistant";
              return (
                <div
                  key={idx}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: isBot ? "flex-start" : "flex-end",
                  }}
                >
                  <div
                    style={{
                      maxWidth: "88%",
                      padding: "0.65rem 0.9rem",
                      borderRadius: isBot ? "0.25rem 1rem 1rem 1rem" : "1rem 0.25rem 1rem 1rem",
                      background: isBot ? "rgba(30, 41, 59, 0.85)" : "linear-gradient(135deg, #0284c7 0%, #0369a1 100%)",
                      color: isBot ? "var(--text-primary)" : "#ffffff",
                      fontSize: "0.825rem",
                      lineHeight: "1.45",
                      border: isBot ? "1px solid rgba(255,255,255,0.08)" : "none",
                      boxShadow: isBot ? "none" : "0 2px 8px rgba(2, 132, 199, 0.25)",
                    }}
                  >
                    {m.content}
                  </div>
                  <span style={{ fontSize: "0.65rem", color: "var(--text-muted)", marginTop: "2px", padding: "0 4px" }}>
                    {m.timestamp}
                  </span>
                </div>
              );
            })}
            {loading && (
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", color: "#00E5FF", fontSize: "0.78rem" }}>
                <RefreshCw className="spin" size={14} color="#00E5FF" />
                <span>AI is analyzing...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Contextual Selectable Options from Question Engine */}
          {currentOptions && currentOptions.length > 0 && !loading && (
            <div
              style={{
                padding: "0.65rem 0.9rem",
                background: "rgba(15, 23, 42, 0.95)",
                borderTop: "1px solid var(--border-subtle)",
                display: "flex",
                flexDirection: "column",
                gap: "0.5rem",
                maxHeight: "220px",
                overflowY: "auto",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.72rem", color: isMultiSelect ? "#00E5FF" : "var(--text-muted)", fontWeight: isMultiSelect ? 600 : 400 }}>
                  {isMultiSelect
                    ? "Select needed emergency support options, then click Continue:"
                    : "Select an option or type below:"}
                </span>
                {isMultiSelect && selectedMultiOptions.length > 0 && (
                  <span
                    style={{
                      fontSize: "0.68rem",
                      color: "#00E5FF",
                      background: "rgba(0, 229, 255, 0.12)",
                      padding: "0.15rem 0.5rem",
                      borderRadius: "12px",
                      border: "1px solid rgba(0, 229, 255, 0.3)",
                      fontWeight: 600,
                    }}
                  >
                    {selectedMultiOptions.length} selected
                  </span>
                )}
              </div>

              <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem" }}>
                {currentOptions.map((opt, i) => {
                  if (isMultiSelect) {
                    const isSelected = selectedMultiOptions.includes(opt);
                    return (
                      <button
                        key={i}
                        type="button"
                        className={`btn ${isSelected ? "btn-primary" : "btn-secondary"}`}
                        style={{
                          fontSize: "0.78rem",
                          padding: "0.35rem 0.8rem",
                          borderRadius: "7px",
                          cursor: "pointer",
                          transition: "all 0.18s cubic-bezier(0.4, 0, 0.2, 1)",
                          background: isSelected
                            ? "linear-gradient(135deg, rgba(0, 191, 255, 0.35) 0%, rgba(0, 128, 255, 0.45) 100%)"
                            : "rgba(255, 255, 255, 0.05)",
                          border: isSelected
                            ? "1.5px solid #00E5FF"
                            : "1px solid rgba(255, 255, 255, 0.14)",
                          color: isSelected ? "#ffffff" : "var(--text-secondary)",
                          boxShadow: isSelected
                            ? "0 0 14px rgba(0, 229, 255, 0.5), inset 0 0 8px rgba(0, 229, 255, 0.25)"
                            : "none",
                          fontWeight: isSelected ? 600 : 400,
                          transform: isSelected ? "translateY(-1px)" : "none",
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "0.4rem",
                        }}
                        onClick={(e) => {
                          e.preventDefault();
                          handleToggleOption(opt);
                        }}
                      >
                        <span
                          style={{
                            display: "inline-flex",
                            alignItems: "center",
                            justifyContent: "center",
                            width: "14px",
                            height: "14px",
                            borderRadius: "3px",
                            border: isSelected ? "1.5px solid #00E5FF" : "1px solid rgba(255, 255, 255, 0.3)",
                            background: isSelected ? "#00E5FF" : "rgba(255, 255, 255, 0.05)",
                            color: "#0f172a",
                            fontSize: "10px",
                            fontWeight: 900,
                            lineHeight: 1,
                          }}
                        >
                          {isSelected ? "✓" : ""}
                        </span>
                        <span>{opt}</span>
                      </button>
                    );
                  }

                  return (
                    <button
                      key={i}
                      type="button"
                      className="btn btn-secondary"
                      style={{
                        fontSize: "0.73rem",
                        padding: "0.25rem 0.6rem",
                        borderRadius: "6px",
                        background: "rgba(255, 255, 255, 0.04)",
                      }}
                      onClick={() => handleSendMessage(opt)}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>

              {isMultiSelect && (
                <div
                  style={{
                    width: "100%",
                    marginTop: "0.25rem",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    flexWrap: "wrap",
                    gap: "0.5rem",
                    borderTop: "1px solid rgba(255, 255, 255, 0.07)",
                    paddingTop: "0.45rem",
                  }}
                >
                  <div style={{ minHeight: "1.2rem", display: "flex", alignItems: "center" }}>
                    {multiSelectError ? (
                      <span
                        style={{
                          color: "#ef4444",
                          fontSize: "0.75rem",
                          fontWeight: 500,
                          display: "flex",
                          alignItems: "center",
                          gap: "0.25rem",
                        }}
                      >
                        ⚠️ Please select at least one option.
                      </span>
                    ) : selectedMultiOptions.length > 0 ? (
                      <span style={{ color: "#38bdf8", fontSize: "0.73rem" }}>
                        Selected: <strong>{selectedMultiOptions.join(", ")}</strong>
                      </span>
                    ) : (
                      <span style={{ color: "var(--text-muted)", fontSize: "0.71rem" }}>
                        Select one or more options above
                      </span>
                    )}
                  </div>

                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{
                      fontSize: "0.76rem",
                      padding: "0.35rem 1.15rem",
                      borderRadius: "6px",
                      fontWeight: 600,
                      background: "linear-gradient(135deg, #00BFFF 0%, #0080FF 100%)",
                      color: "#ffffff",
                      border: "none",
                      cursor: "pointer",
                      boxShadow: "0 2px 10px rgba(0, 191, 255, 0.4)",
                      transition: "all 0.15s ease",
                    }}
                    onClick={(e) => {
                      e.preventDefault();
                      handleContinueMultiSelect();
                    }}
                  >
                    Continue
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Input Box */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
            style={{
              padding: "0.75rem",
              borderTop: "1px solid var(--border-subtle)",
              display: "flex",
              gap: "0.5rem",
              background: "rgba(10, 22, 40, 0.9)",
            }}
          >
            <input
              type="text"
              className="form-input"
              placeholder="Type message in English, Tamil, or Thanglish..."
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && e.nativeEvent?.isComposing) e.preventDefault();
              }}
              disabled={loading}
              style={{ fontSize: "0.8125rem", padding: "0.5rem 0.75rem" }}
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading || !inputMessage.trim()}
              style={{ padding: "0.5rem 0.75rem" }}
            >
              <Send size={15} />
            </button>
          </form>
        </div>

        {/* Right Column: Live Map + Incident Plan Preview */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem", height: "100%", overflowY: "auto" }}>
          {/* Top: Incident Summary Card */}
          <div className="card" style={{ padding: "0.9rem 1.1rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.5rem" }}>
              <div>
                <span
                  style={{
                    background:
                      incident.severity === "CRITICAL"
                        ? "#ef4444"
                        : incident.severity === "HIGH"
                        ? "#f97316"
                        : "#eab308",
                    color: "white",
                    padding: "2px 7px",
                    borderRadius: "4px",
                    fontSize: "10px",
                    fontWeight: 800,
                    letterSpacing: "0.05em",
                  }}
                >
                  {incident.severity || "HIGH"} DISASTER
                </span>
                <h2 style={{ fontSize: "1.15rem", fontWeight: 700, margin: "0.3rem 0 0.15rem" }}>
                  {incident.title || "Emergency Disaster Incident (Drafting...)"}
                </h2>
                <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)", display: "flex", alignItems: "center", gap: "0.4rem" }}>
                  <MapPin size={13} color="#00E5FF" />
                  <span>{incident.address || incident.location_text || "Awaiting exact location..."}</span>
                </div>
              </div>

              {incident.latitude && incident.longitude && (
                <div style={{ textAlign: "right", fontFamily: "var(--font-mono)", fontSize: "0.75rem", color: "var(--text-muted)" }}>
                  <div>LAT: {incident.latitude.toFixed(4)}</div>
                  <div>LNG: {incident.longitude.toFixed(4)}</div>
                </div>
              )}
            </div>

            {/* Quick Metrics Bar */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(4, 1fr)",
                gap: "0.6rem",
                marginTop: "0.75rem",
                paddingTop: "0.75rem",
                borderTop: "1px solid var(--border-subtle)",
              }}
            >
              <div>
                <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>AFFECTED AREA</div>
                <div style={{ fontSize: "0.95rem", fontWeight: 700, color: "var(--text-primary)" }}>
                  {incident.affected_area_km2 ? `${incident.affected_area_km2.toFixed(1)} km²` : "Awaiting area"}
                </div>
              </div>
              <div>
                <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>REPORTED POPULATION</div>
                <div style={{ fontSize: "0.95rem", fontWeight: 700, color: "#38bdf8" }}>
                  {incident.reported_population ? incident.reported_population.toLocaleString() : "Pending"}
                </div>
              </div>
              <div>
                <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>ESTIMATED POPULATION</div>
                <div style={{ fontSize: "0.95rem", fontWeight: 700, color: "#a855f7" }}>
                  {incident.estimated_population
                    ? `~${incident.estimated_population.toLocaleString()} (Est)`
                    : "Population estimate unavailable"}
                </div>
              </div>
              <div>
                <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>STRANDED / EVACUATION</div>
                <div style={{ fontSize: "0.95rem", fontWeight: 700, color: incident.evacuation_required ? "#ef4444" : "#10b981" }}>
                  {incident.stranded_population ? `${incident.stranded_population} Stranded` : (incident.evacuation_required ? "Evac Required" : "No Evac")}
                </div>
              </div>
            </div>
          </div>

          {/* Middle: Map Component */}
          <div className="card" style={{ height: "300px", padding: 0, overflow: "hidden", position: "relative" }}>
            <DisasterMap
              disasters={
                incident.latitude && incident.longitude
                  ? [
                      {
                        id: "DRAFT-ACTIVE",
                        disaster_type: incident.disaster_type || "Flood",
                        severity: incident.severity || "HIGH",
                        latitude: incident.latitude,
                        longitude: incident.longitude,
                        location_name: incident.address || "Target Zone",
                        affected_polygon: incident.affected_polygon ? JSON.stringify(incident.affected_polygon) : null,
                      },
                    ]
                  : []
              }
              hazards={hazards}
              roads={roads}
              activeRoute={
                draftData?.route
                  ? {
                      waypoint_coordinates: JSON.stringify(draftData.route.waypoints || []),
                      status: "ACTIVE",
                    }
                  : null
              }
              center={incident.latitude && incident.longitude ? [incident.latitude, incident.longitude] : null}
              onMapClick={(latlng) => {
                if (!incident.latitude) {
                  handleSendMessage(`GPS location is latitude ${latlng[0].toFixed(5)}, longitude ${latlng[1].toFixed(5)}`);
                }
              }}
            />
          </div>

          {/* Bottom: Resource Planning & Inventory Shortage Table */}
          <div className="card" style={{ padding: "0.9rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.6rem" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <Package size={17} color="#00E5FF" />
                <h3 style={{ fontSize: "0.95rem", fontWeight: 700, margin: 0 }}>Resource Allocation & Inventory Comparison</h3>
              </div>

              {isShortage && (
                <span className="badge badge-critical" style={{ fontSize: "0.72rem", padding: "0.2rem 0.6rem" }}>
                  SHORTAGE DETECTED
                </span>
              )}
            </div>

            {/* Table */}
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem", textAlign: "left" }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid var(--border-subtle)", color: "var(--text-muted)" }}>
                    <th style={{ padding: "0.45rem" }}>RESOURCE TYPE</th>
                    <th style={{ padding: "0.45rem" }}>REQUIRED</th>
                    <th style={{ padding: "0.45rem" }}>AVAILABLE (DEPOT)</th>
                    <th style={{ padding: "0.45rem" }}>SHORTAGE</th>
                    <th style={{ padding: "0.45rem" }}>STATUS</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { key: "vehicles", label: "Rescue Vehicles", icon: Truck },
                    { key: "ambulances", label: "Ambulances", icon: ShieldAlert },
                    { key: "volunteers", label: "Field Volunteers", icon: Users },
                    { key: "food", label: "Food Rations", icon: Package },
                    { key: "water", label: "Drinking Water", icon: Package },
                    { key: "medical_kits", label: "Medical Kits", icon: Package },
                    { key: "emergency_kits", label: "Emergency Kits", icon: Package },
                  ].map((res) => {
                    const row = invComp[res.key] || { required: reqs[res.key] || 0, available: 0, shortage: 0 };
                    const hasShortage = row.shortage > 0;
                    return (
                      <tr key={res.key} style={{ borderBottom: "1px solid rgba(255,255,255,0.04)" }}>
                        <td style={{ padding: "0.45rem", fontWeight: 600, color: "var(--text-primary)" }}>{res.label}</td>
                        <td style={{ padding: "0.45rem", color: "#38bdf8", fontWeight: 700 }}>
                          {row.required.toLocaleString()} {row.unit || ""}
                        </td>
                        <td style={{ padding: "0.45rem", color: "#94a3b8" }}>
                          {row.available.toLocaleString()} {row.unit || ""}
                        </td>
                        <td style={{ padding: "0.45rem", color: hasShortage ? "#ef4444" : "#34d399", fontWeight: 700 }}>
                          {hasShortage ? `-${row.shortage.toLocaleString()}` : "0"}
                        </td>
                        <td style={{ padding: "0.45rem" }}>
                          {hasShortage ? (
                            <span style={{ color: "#ef4444", fontSize: "0.72rem", fontWeight: 700 }}>SHORTAGE</span>
                          ) : (
                            <span style={{ color: "#10b981", fontSize: "0.72rem" }}>Adequate</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {/* Confirmation Success Modal */}
      {confirmationResult && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.8)",
            backdropFilter: "blur(8px)",
            zIndex: 9999,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem",
          }}
        >
          <div
            className="card"
            style={{
              maxWidth: "500px",
              width: "100%",
              border: "1px solid #10b981",
              boxShadow: "0 0 30px rgba(16, 185, 129, 0.3)",
              display: "flex",
              flexDirection: "column",
              gap: "1rem",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "#10b981" }}>
              <CheckCircle size={28} />
              <h2 style={{ fontSize: "1.2rem", fontWeight: 700, margin: 0 }}>Incident Confirmed & Deployed!</h2>
            </div>
            <p style={{ fontSize: "0.85rem", color: "var(--text-secondary)", lineHeight: 1.5 }}>
              All disaster records, relief missions, hazard boundaries, resource quotas, and initial hazard-aware routes have
              been established deterministically across the system.
            </p>
            <div style={{ background: "rgba(255,255,255,0.03)", padding: "0.75rem", borderRadius: "0.375rem", fontSize: "0.8rem" }}>
              <div><strong>Disaster ID:</strong> {confirmationResult.disaster_id}</div>
              <div><strong>Mission ID:</strong> {confirmationResult.mission_id}</div>
              {confirmationResult.route_id && <div><strong>Route ID:</strong> {confirmationResult.route_id}</div>}
              <div><strong>Hazards Created:</strong> {confirmationResult.hazards_created?.length || 0}</div>
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
              <button className="btn btn-secondary" onClick={() => setConfirmationResult(null)}>
                Close
              </button>
              <button
                className="btn btn-primary"
                onClick={() => navigate(`/missions/${confirmationResult.mission_id}`)}
              >
                Go to Mission <ArrowRight size={14} />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Plan Modal */}
      {showEditModal && editForm && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.8)",
            backdropFilter: "blur(8px)",
            zIndex: 9999,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem",
          }}
        >
          <div
            className="card"
            style={{
              maxWidth: "600px",
              width: "100%",
              maxHeight: "90vh",
              overflowY: "auto",
              display: "flex",
              flexDirection: "column",
              gap: "1rem",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ fontSize: "1.1rem", fontWeight: 700, margin: 0 }}>Edit Incident Response Plan</h2>
              <button className="btn btn-secondary" style={{ padding: "0.2rem 0.5rem" }} onClick={() => setShowEditModal(false)}>
                <X size={15} />
              </button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
              <div className="form-group">
                <label className="form-label">Disaster Type</label>
                <select
                  className="form-select"
                  value={editForm.incident.disaster_type || "Flood"}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, disaster_type: e.target.value },
                    })
                  }
                >
                  <option value="Flood">Flood</option>
                  <option value="Cyclone">Cyclone</option>
                  <option value="Earthquake">Earthquake</option>
                  <option value="Landslide">Landslide</option>
                  <option value="Fire">Fire</option>
                  <option value="Other">Other</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Severity Level</label>
                <select
                  className="form-select"
                  value={editForm.incident.severity || "HIGH"}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, severity: e.target.value },
                    })
                  }
                >
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="CRITICAL">CRITICAL</option>
                </select>
              </div>

              <div className="form-group" style={{ gridColumn: "span 2" }}>
                <label className="form-label">Location Name / Address</label>
                <input
                  type="text"
                  className="form-input"
                  value={editForm.incident.location_text || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, location_text: e.target.value },
                    })
                  }
                />
              </div>

              <div className="form-group">
                <label className="form-label">Latitude</label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  value={editForm.incident.latitude || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, latitude: parseFloat(e.target.value) },
                    })
                  }
                />
              </div>

              <div className="form-group">
                <label className="form-label">Longitude</label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  value={editForm.incident.longitude || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, longitude: parseFloat(e.target.value) },
                    })
                  }
                />
              </div>

              <div className="form-group">
                <label className="form-label">Affected Area (km²)</label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  value={editForm.incident.affected_area_km2 || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, affected_area_km2: parseFloat(e.target.value) },
                    })
                  }
                />
              </div>

              <div className="form-group">
                <label className="form-label">Reported Population</label>
                <input
                  type="number"
                  className="form-input"
                  value={editForm.incident.reported_population || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, reported_population: parseInt(e.target.value) },
                    })
                  }
                />
              </div>

              <div className="form-group">
                <label className="form-label">Stranded Population</label>
                <input
                  type="number"
                  className="form-input"
                  value={editForm.incident.stranded_population || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, stranded_population: parseInt(e.target.value) },
                    })
                  }
                />
              </div>

              <div className="form-group">
                <label className="form-label">Injured Population</label>
                <input
                  type="number"
                  className="form-input"
                  value={editForm.incident.injured_population || ""}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      incident: { ...editForm.incident, injured_population: parseInt(e.target.value) },
                    })
                  }
                />
              </div>

              <div className="form-group" style={{ gridColumn: "span 2" }}>
                <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.85rem", cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={Boolean(editForm.incident.evacuation_required)}
                    onChange={(e) =>
                      setEditForm({
                        ...editForm,
                        incident: { ...editForm.incident, evacuation_required: e.target.checked },
                      })
                    }
                  />
                  <span>Evacuation Protocol Active</span>
                </label>
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1rem" }}>
              <button className="btn btn-secondary" onClick={() => setShowEditModal(false)}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={handleSaveEdit}>
                Save Changes
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
