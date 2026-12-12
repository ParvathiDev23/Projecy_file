import React, { useState, useEffect } from "react";
import { Camera, Upload, AlertTriangle, Cpu, Image as ImageIcon } from "lucide-react";
import { api, API_BASE_URL } from "../services/api";

export default function DetectionPage() {
  const [modelStatus, setModelStatus] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [detectionResults, setDetectionResults] = useState([]);
  const [convertedIds, setConvertedIds] = useState([]);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    loadModelStatus();
  }, []);

  const loadModelStatus = async () => {
    try {
      const res = await api.getDetectionStatus();
      setModelStatus(res.data);
    } catch (e) {
      console.error(e);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      setDetectionResults([]);
      setConvertedIds([]);
      setErrorMessage("");
    }
  };

  const handleRunInference = async () => {
    if (!selectedFile) {
      alert("Please upload a disaster field image first.");
      return;
    }

    setIsProcessing(true);
    setDetectionResults([]);
    setErrorMessage("");

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("latitude", "11.0168");
      formData.append("longitude", "76.9558");

      const res = await api.uploadDetectionImage(formData);
      setDetectionResults(res.data);
      if (res.data.length === 0) {
        setErrorMessage("Inference completed. No hazards detected in the uploaded image frame.");
      }
    } catch (err) {
      const detail = err.response?.data?.detail || err.message;
      setErrorMessage(detail);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleConvertToHazard = async (det) => {
    try {
      await api.convertToHazard(det);
      setConvertedIds([...convertedIds, det.detection_id]);
      alert(`Detection ${det.detection_id} successfully converted to structured HazardEvent! Awaiting operator authorization in Hazards view.`);
    } catch (err) {
      alert("Error converting detection to HazardEvent");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div>
        <h1 style={{ fontSize: "1.25rem", fontWeight: 700, display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Camera size={22} color="#3b82f6" /> AI Visual Hazard Detection (Edge YOLOv8)
        </h1>
        <p style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
          IEEE Computer Vision Pipeline &bull; Target Classes: flood_water, debris, blocked_road, damaged_structure, fallen_tree
        </p>
      </div>

      {/* Model Status Card */}
      <div className="card" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <Cpu size={24} color="#06b6d4" />
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <strong>Ultralytics YOLOv8 Inference Engine</strong>
              <span className={`badge ${modelStatus?.weights_loaded ? "badge-safe" : "badge-critical"}`}>
                {modelStatus?.weights_loaded ? "WEIGHTS LOADED (OPERATIONAL)" : "YOLO MODEL IS NOT CONFIGURED"}
              </span>
            </div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
              {modelStatus?.message || "Checking edge model status..."}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
          {modelStatus?.supported_classes?.map(cls => (
            <span key={cls} className="badge badge-neutral" style={{ fontSize: "0.7rem" }}>
              {cls}
            </span>
          ))}
        </div>
      </div>

      {/* Upload and Detection Layout */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1.2fr", gap: "1.5rem" }}>
        {/* Left Column: Image Upload & Controls */}
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <h3 style={{ fontSize: "0.95rem", fontWeight: 600 }}>Field Imagery Input</h3>

          <div
            style={{
              border: "2px dashed var(--border-default)",
              borderRadius: "0.5rem",
              padding: "2.5rem 1rem",
              textAlign: "center",
              cursor: "pointer",
              background: "var(--bg-surface-elevated)"
            }}
            onClick={() => document.getElementById("file-upload").click()}
          >
            <Upload size={32} color="var(--text-muted)" style={{ margin: "0 auto 0.5rem" }} />
            <div style={{ fontSize: "0.875rem", fontWeight: 600 }}>Upload Field Camera / Drone Image</div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>Supports JPG, PNG, WEBP</div>
            <input
              id="file-upload"
              type="file"
              accept="image/*"
              style={{ display: "none" }}
              onChange={handleFileChange}
            />
          </div>

          <button
            className="btn btn-primary"
            style={{ width: "100%", padding: "0.6rem" }}
            onClick={handleRunInference}
            disabled={!selectedFile || isProcessing}
          >
            {isProcessing ? "Executing YOLOv8 Inference..." : "Run AI Hazard Detection"}
          </button>
        </div>

        {/* Right Column: Visual Result & Structured Detection Cards */}
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <h3 style={{ fontSize: "0.95rem", fontWeight: 600 }}>Inference Results</h3>

          {previewUrl ? (
            <div style={{ border: "1px solid var(--border-subtle)", borderRadius: "0.5rem", overflow: "hidden", maxHeight: "320px", display: "flex", justifyContent: "center", background: "#050811" }}>
              <img
                src={
                  detectionResults.length > 0 && detectionResults[0].annotated_image_url
                    ? `${API_BASE_URL}${detectionResults[0].annotated_image_url}`
                    : previewUrl
                }
                alt="Field preview"
                style={{ maxHeight: "320px", maxWidth: "100%", objectFit: "contain" }}
              />
            </div>
          ) : (
            <div style={{ height: "200px", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", color: "var(--text-muted)", fontSize: "0.85rem" }}>
              <ImageIcon size={32} style={{ marginBottom: "0.5rem" }} />
              Upload a disaster image to begin detection.
            </div>
          )}

          {errorMessage && (
            <div style={{ background: "rgba(239, 68, 68, 0.15)", border: "1px solid rgba(239, 68, 68, 0.3)", borderRadius: "0.375rem", padding: "0.75rem", fontSize: "0.8rem", color: "#fca5a5" }}>
              {errorMessage}
            </div>
          )}

          {/* Detections List */}
          {detectionResults.length > 0 && (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              <h4 style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                Detected Hazards ({detectionResults.length})
              </h4>
              {detectionResults.map((det) => (
                <div
                  key={det.detection_id}
                  style={{
                    background: "var(--bg-surface-elevated)",
                    border: "1px solid var(--border-subtle)",
                    borderRadius: "0.375rem",
                    padding: "0.75rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center"
                  }}
                >
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                      <strong style={{ color: "#f87171" }}>{det.hazard_type.toUpperCase()}</strong>
                      <span className="badge badge-warning">{(det.confidence * 100).toFixed(1)}% CONF</span>
                    </div>
                    <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: "2px" }}>
                      ID: {det.detection_id} &bull; Model: {det.model_version}
                    </div>
                  </div>

                  <div>
                    {convertedIds.includes(det.detection_id) ? (
                      <span className="badge badge-safe">CONVERTED</span>
                    ) : (
                      <button
                        className="btn btn-primary"
                        style={{ fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}
                        onClick={() => handleConvertToHazard(det)}
                      >
                        Convert to HazardEvent
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
