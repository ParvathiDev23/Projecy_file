import json
import datetime
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import RoadSegment, AuditRecord, AlertItem
from backend.app.schemas.schemas import RoadSegmentResponse, RoadSegmentCreate, RoadStatusUpdate
from backend.app.routing.rerouting import DynamicReroutingService
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/roads", tags=["Road Network"])

def format_road_response(seg: RoadSegment) -> RoadSegmentResponse:
    """Serializes a RoadSegment ORM object including parsed street polyline geometry."""
    try:
        geom = json.loads(seg.geometry) if isinstance(seg.geometry, str) else (seg.geometry or [])
    except Exception:
        geom = []
    if not geom:
        geom = [[seg.start_lat, seg.start_lng], [seg.end_lat, seg.end_lng]]
    return RoadSegmentResponse(
        segment_id=seg.segment_id,
        name=seg.name,
        start_node=seg.start_node,
        end_node=seg.end_node,
        start_lat=seg.start_lat,
        start_lng=seg.start_lng,
        end_lat=seg.end_lat,
        end_lng=seg.end_lng,
        distance_km=seg.distance_km,
        estimated_time_min=seg.estimated_time_min,
        risk_score=seg.risk_score,
        availability=seg.availability,
        road_type=seg.road_type,
        capacity_tonnes=seg.capacity_tonnes,
        geometry=geom,
        updated_at=seg.updated_at,
    )

@router.get("", response_model=List[RoadSegmentResponse])
def list_roads(
    availability: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(RoadSegment)
    if availability:
        query = query.filter(RoadSegment.availability == availability)
    return [format_road_response(s) for s in query.order_by(RoadSegment.segment_id.asc()).all()]

@router.get("/{segment_id}", response_model=RoadSegmentResponse)
def get_road(segment_id: str, db: Session = Depends(get_db)):
    seg = db.query(RoadSegment).filter(RoadSegment.segment_id == segment_id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Road segment not found")
    return format_road_response(seg)

@router.post("", response_model=RoadSegmentResponse)
def create_road_segment(payload: RoadSegmentCreate, db: Session = Depends(get_db)):
    existing = db.query(RoadSegment).filter(RoadSegment.segment_id == payload.segment_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Segment ID already exists")

    geom = payload.geometry if payload.geometry else [[payload.start_lat, payload.start_lng], [payload.end_lat, payload.end_lng]]
    seg = RoadSegment(
        segment_id=payload.segment_id,
        name=payload.name,
        start_node=payload.start_node,
        end_node=payload.end_node,
        start_lat=payload.start_lat,
        start_lng=payload.start_lng,
        end_lat=payload.end_lat,
        end_lng=payload.end_lng,
        distance_km=payload.distance_km,
        estimated_time_min=payload.estimated_time_min,
        risk_score=payload.risk_score,
        availability=payload.availability,
        road_type=payload.road_type,
        capacity_tonnes=payload.capacity_tonnes,
        geometry=json.dumps(geom),
        updated_at=datetime.datetime.utcnow()
    )
    db.add(seg)
    db.commit()
    db.refresh(seg)
    return format_road_response(seg)

@router.put("/{segment_id}/status")
def update_road_status(segment_id: str, payload: RoadStatusUpdate, db: Session = Depends(get_db)):
    seg = db.query(RoadSegment).filter(RoadSegment.segment_id == segment_id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Road segment not found")

    old_state = {"availability": seg.availability, "risk_score": seg.risk_score}
    seg.availability = payload.availability
    if payload.risk_score is not None:
        seg.risk_score = payload.risk_score
    elif payload.availability == "BLOCKED":
        seg.risk_score = 1.0
    elif payload.availability == "OPEN":
        seg.risk_score = min(seg.risk_score, 0.1)

    seg.updated_at = datetime.datetime.utcnow()

    reroute_results = []
    if payload.trigger_reroute and seg.availability in ["BLOCKED", "RISKY"]:
        reroute_results = DynamicReroutingService.evaluate_and_reroute_segment(
            db=db,
            affected_segment_id=segment_id,
            reason=f"Road Segment {segment_id} ({seg.name}) manually set to {seg.availability} ({payload.reason})."
        )

    # If marked BLOCKED, raise alert
    if seg.availability == "BLOCKED":
        alert = AlertItem(
            alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}" if 'uuid' in globals() else f"ALT-ROAD-{segment_id}",
            alert_type="ROAD_BLOCKED",
            severity="CRITICAL",
            title=f"ROAD CLOSED: {seg.name}",
            message=f"Segment {segment_id} is marked BLOCKED. Passability suspended across network.",
            related_entity_type="RoadSegment",
            related_entity_id=segment_id,
            action_url="/roads"
        )
        db.add(alert)

    # Audit log
    audit = AuditRecord(
        record_id=f"AUD-{segment_id}-{datetime.datetime.utcnow().strftime('%H%M%S')}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Admin",
        action="OVERRIDE_ROAD_STATUS",
        entity_type="RoadSegment",
        entity_id=segment_id,
        old_state=json.dumps(old_state),
        new_state=json.dumps({"availability": seg.availability, "risk_score": seg.risk_score}),
        justification=payload.reason or "Human operator road override"
    )
    db.add(audit)
    db.commit()
    manager.broadcast_sync("ROAD_STATUS_UPDATED", {"segment_id": segment_id, "availability": seg.availability, "reroutes": len(reroute_results)})

    return {
        "status": "success",
        "segment_id": segment_id,
        "availability": seg.availability,
        "risk_score": seg.risk_score,
        "dynamic_reroutes_triggered": len(reroute_results),
        "reroute_details": reroute_results
    }
