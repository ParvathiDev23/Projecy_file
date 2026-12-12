import os
import uuid
import shutil
import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import HazardEvent, DisasterEvent, RoadSegment, AlertItem, AuditRecord
from backend.app.schemas.schemas import DetectionResult
from backend.app.ai.detector import YOLOHazardDetector
from backend.app.routing.graph import haversine_distance_km

router = APIRouter(prefix="/api/detection", tags=["AI Hazard Detection"])

UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/status")
def detection_status():
    return YOLOHazardDetector.get_status()

@router.post("/image", response_model=List[DetectionResult])
async def upload_and_detect(
    file: UploadFile = File(...),
    disaster_id: Optional[str] = Form(None),
    latitude: Optional[float] = Form(11.0168),
    longitude: Optional[float] = Form(76.9558),
    auto_create_hazard: Optional[bool] = Form(False),
    db: Session = Depends(get_db)
):
    # Validate extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".bmp"]:
        raise HTTPException(status_code=400, detail="Invalid image format. Supported: JPG, PNG, WEBP, BMP.")

    filename = f"field_{uuid.uuid4().hex[:8]}{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)

    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Run real YOLOv8 inference
    try:
        detections_raw = YOLOHazardDetector.detect_hazards(image_path=filepath)
    except RuntimeError as re:
        raise HTTPException(status_code=503, detail=str(re))

    # Find nearest road segment if coordinates provided
    nearest_seg_id = None
    if latitude and longitude:
        all_segs = db.query(RoadSegment).all()
        best_d = float('inf')
        for s in all_segs:
            d = haversine_distance_km(latitude, longitude, s.start_lat, s.start_lng)
            if d < best_d and d < 5.0: # within 5km radius
                best_d = d
                nearest_seg_id = s.segment_id

    results = []
    now = datetime.datetime.utcnow()

    for d in detections_raw:
        res = DetectionResult(
            detection_id=d["detection_id"],
            disaster_id=disaster_id,
            hazard_type=d["hazard_type"],
            confidence=d["confidence"],
            image_location=f"/static/uploads/{filename}",
            latitude=latitude or 11.0168,
            longitude=longitude or 76.9558,
            observed_at=now,
            affected_road_segment=nearest_seg_id,
            bounding_box=d.get("bounding_box"),
            annotated_image_url=d.get("annotated_image_url"),
            model_version=d.get("model_version", "YOLOv8 Ultralytics")
        )
        results.append(res)

        if auto_create_hazard:
            haz = HazardEvent(
                id=f"HAZ-{uuid.uuid4().hex[:8].upper()}",
                disaster_id=disaster_id,
                hazard_type=d["hazard_type"],
                severity="HIGH",
                confidence=d["confidence"],
                latitude=latitude or 11.0168,
                longitude=longitude or 76.9558,
                source="AI detection",
                image_url=d.get("annotated_image_url") or f"/static/uploads/{filename}",
                affected_road_segment_id=nearest_seg_id,
                status="UNCONFIRMED",
                observation_time=now,
                created_at=now
            )
            db.add(haz)

    if auto_create_hazard and results:
        db.commit()

    return results

@router.post("/convert-to-hazard")
def convert_detection_to_hazard(payload: DetectionResult, db: Session = Depends(get_db)):
    haz_id = f"HAZ-{uuid.uuid4().hex[:8].upper()}"
    new_haz = HazardEvent(
        id=haz_id,
        disaster_id=payload.disaster_id,
        hazard_type=payload.hazard_type,
        severity="HIGH" if payload.confidence > 0.8 else "MEDIUM",
        confidence=payload.confidence,
        latitude=payload.latitude,
        longitude=payload.longitude,
        source="AI detection",
        image_url=payload.annotated_image_url or payload.image_location,
        affected_road_segment_id=payload.affected_road_segment,
        status="UNCONFIRMED",
        observation_time=datetime.datetime.utcnow(),
        created_at=datetime.datetime.utcnow()
    )
    db.add(new_haz)

    # Create Alert
    alert = AlertItem(
        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
        alert_type="NEW_HAZARD",
        severity="WARNING",
        title=f"AI Hazard Logged: {payload.hazard_type.replace('_', ' ').title()}",
        message=f"Converted from YOLOv8 detection {payload.detection_id} (conf: {payload.confidence*100:.1f}%). Requires operator review.",
        related_entity_type="HazardEvent",
        related_entity_id=haz_id,
        action_url="/hazards"
    )
    db.add(alert)

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Vision Perception Layer",
        action="CONVERT_DETECTION_TO_HAZARD",
        entity_type="HazardEvent",
        entity_id=haz_id,
        old_state="{}",
        new_state=f"{{\"hazard_id\": \"{haz_id}\", \"type\": \"{payload.hazard_type}\"}}",
        justification="Perception to operational state conversion"
    )
    db.add(audit)

    db.commit()
    db.refresh(new_haz)
    return {"status": "success", "hazard_id": new_haz.id, "message": "Detection converted to HazardEvent."}
