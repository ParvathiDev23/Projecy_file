import os
import uuid
import shutil
import datetime
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import HazardEvent, DisasterEvent, RoadSegment, AlertItem, AuditRecord
from backend.app.schemas.schemas import DetectionResult
from backend.app.ai.detector import YOLOHazardDetector
from backend.app.routing.graph import haversine_distance_km
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/detection", tags=["AI Hazard Detection"])

_ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
UPLOAD_DIR = _ROOT_DIR / "static" / "uploads"
DETECTIONS_DIR = _ROOT_DIR / "static" / "detections"
SAMPLES_DIR = _ROOT_DIR / "ml" / "datasets" / "samples"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DETECTIONS_DIR, exist_ok=True)


def _run_detection_pipeline(
    db: Session,
    filepath: Path,
    public_image_url: str,
    disaster_id: Optional[str],
    latitude: float,
    longitude: float,
    auto_create_hazard: bool,
    segment_id_override: Optional[str] = None,
) -> List[DetectionResult]:
    """Runs real YOLOv8 inference on an image file and links nearest road segment."""
    try:
        detections_raw = YOLOHazardDetector.detect_hazards(
            image_path=str(filepath),
            output_dir=str(DETECTIONS_DIR),
        )
    except RuntimeError as re:
        raise HTTPException(status_code=503, detail=str(re))

    nearest_seg_id = segment_id_override
    if not nearest_seg_id and latitude and longitude:
        all_segs = db.query(RoadSegment).all()
        best_d = float("inf")
        for s in all_segs:
            d = haversine_distance_km(latitude, longitude, s.start_lat, s.start_lng)
            if d < best_d and d < 10.0:
                best_d = d
                nearest_seg_id = s.segment_id

    results: List[DetectionResult] = []
    now = datetime.datetime.utcnow()

    for d in detections_raw:
        res = DetectionResult(
            detection_id=d["detection_id"],
            disaster_id=disaster_id,
            hazard_type=d["hazard_type"],
            confidence=d["confidence"],
            image_location=public_image_url,
            latitude=latitude,
            longitude=longitude,
            observed_at=now,
            affected_road_segment=nearest_seg_id,
            bounding_box=d.get("bounding_box"),
            annotated_image_url=d.get("annotated_image_url"),
            model_version=d.get("model_version", "YOLOv8 Ultralytics"),
        )
        results.append(res)

        if auto_create_hazard:
            haz = HazardEvent(
                id=f"HAZ-{uuid.uuid4().hex[:8].upper()}",
                disaster_id=disaster_id,
                hazard_type=d["hazard_type"],
                severity="HIGH",
                confidence=d["confidence"],
                latitude=latitude,
                longitude=longitude,
                source="AI detection",
                image_url=d.get("annotated_image_url") or public_image_url,
                affected_road_segment_id=nearest_seg_id,
                status="UNCONFIRMED",
                observation_time=now,
                created_at=now,
            )
            db.add(haz)

    if auto_create_hazard and results:
        db.commit()
        manager.broadcast_sync("HAZARD_CREATED", {"count": len(results)})

    return results


@router.get("/status")
def detection_status():
    return YOLOHazardDetector.get_status()


@router.get("/samples")
def list_field_samples():
    """Lists bundled field disaster camera images available for live YOLOv8 inference."""
    if not SAMPLES_DIR.exists():
        return []
    samples = []
    for p in sorted(SAMPLES_DIR.iterdir()):
        if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp", ".bmp"]:
            samples.append({
                "filename": p.name,
                "label": p.stem.replace("_", " ").title(),
            })
    return samples


@router.post("/run-sample", response_model=List[DetectionResult])
def run_sample_detection(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
):
    """Runs real YOLOv8 inference on one of the bundled field camera sample images."""
    fname = os.path.basename(str(payload.get("filename") or ""))
    src = SAMPLES_DIR / fname
    if not fname or not src.exists():
        raise HTTPException(status_code=404, detail="Sample field image not found.")

    copy_name = f"sample_{uuid.uuid4().hex[:8]}{src.suffix.lower()}"
    dest = UPLOAD_DIR / copy_name
    shutil.copyfile(src, dest)

    lat = float(payload.get("latitude") or 11.0168)
    lng = float(payload.get("longitude") or 76.9558)
    return _run_detection_pipeline(
        db=db,
        filepath=dest,
        public_image_url=f"/static/uploads/{copy_name}",
        disaster_id=payload.get("disaster_id"),
        latitude=lat,
        longitude=lng,
        auto_create_hazard=bool(payload.get("auto_create_hazard", False)),
        segment_id_override=payload.get("affected_road_segment_id"),
    )


@router.post("/image", response_model=List[DetectionResult])
async def upload_and_detect(
    file: UploadFile = File(...),
    disaster_id: Optional[str] = Form(None),
    latitude: Optional[float] = Form(11.0168),
    longitude: Optional[float] = Form(76.9558),
    affected_road_segment_id: Optional[str] = Form(None),
    auto_create_hazard: Optional[bool] = Form(False),
    db: Session = Depends(get_db)
):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".bmp"]:
        raise HTTPException(status_code=400, detail="Invalid image format. Supported: JPG, PNG, WEBP, BMP.")

    filename = f"field_{uuid.uuid4().hex[:8]}{ext}"
    filepath = UPLOAD_DIR / filename

    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return _run_detection_pipeline(
        db=db,
        filepath=filepath,
        public_image_url=f"/static/uploads/{filename}",
        disaster_id=disaster_id,
        latitude=float(latitude or 11.0168),
        longitude=float(longitude or 76.9558),
        auto_create_hazard=bool(auto_create_hazard),
        segment_id_override=affected_road_segment_id,
    )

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
    manager.broadcast_sync("HAZARD_CREATED", {"hazard_id": new_haz.id})
    return {"status": "success", "hazard_id": new_haz.id, "message": "Detection converted to HazardEvent."}
