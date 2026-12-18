import uuid
import json
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import HazardEvent, RoadSegment, AlertItem, AuditRecord
from backend.app.schemas.schemas import HazardCreate, HazardConfirmReject, HazardResponse
from backend.app.routing.rerouting import DynamicReroutingService
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/hazards", tags=["Hazards"])

@router.get("", response_model=List[HazardResponse])
def list_hazards(
    status: Optional[str] = None,
    disaster_id: Optional[str] = None,
    severity: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(HazardEvent)
    if status:
        query = query.filter(HazardEvent.status == status)
    if disaster_id:
        query = query.filter(HazardEvent.disaster_id == disaster_id)
    if severity:
        query = query.filter(HazardEvent.severity == severity)
    return query.order_by(HazardEvent.observation_time.desc()).all()

@router.post("", response_model=HazardResponse)
def create_hazard(payload: HazardCreate, db: Session = Depends(get_db)):
    hazard_id = f"HAZ-{uuid.uuid4().hex[:8].upper()}"

    new_hazard = HazardEvent(
        id=hazard_id,
        disaster_id=payload.disaster_id,
        hazard_type=payload.hazard_type,
        severity=payload.severity,
        confidence=payload.confidence,
        latitude=payload.latitude,
        longitude=payload.longitude,
        source=payload.source,
        image_url=payload.image_url,
        affected_road_segment_id=payload.affected_road_segment_id,
        status=payload.status,
        observation_time=datetime.datetime.utcnow(),
        created_at=datetime.datetime.utcnow()
    )
    db.add(new_hazard)

    # High severity alert
    alert = AlertItem(
        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
        alert_type="NEW_HAZARD",
        severity="CRITICAL" if payload.severity == "CRITICAL" else "WARNING",
        title=f"Hazard Reported: {payload.hazard_type.replace('_', ' ').title()}",
        message=f"Observed via {payload.source} with confidence {payload.confidence*100:.1f}%. Awaiting operator confirmation.",
        related_entity_type="HazardEvent",
        related_entity_id=hazard_id,
        action_url=f"/hazards"
    )
    db.add(alert)

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Vision Edge / Field Reporter",
        action="REPORT_HAZARD",
        entity_type="HazardEvent",
        entity_id=hazard_id,
        old_state="{}",
        new_state=json.dumps({"type": payload.hazard_type, "severity": payload.severity, "source": payload.source}),
        justification="Hazard observation intake"
    )
    db.add(audit)

    db.commit()
    db.refresh(new_hazard)
    manager.broadcast_sync("HAZARD_CREATED", {"id": hazard_id})
    return new_hazard

@router.get("/{hazard_id}", response_model=HazardResponse)
def get_hazard(hazard_id: str, db: Session = Depends(get_db)):
    h = db.query(HazardEvent).filter(HazardEvent.id == hazard_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hazard not found")
    return h

@router.put("/{hazard_id}/confirm")
def confirm_hazard(hazard_id: str, payload: HazardConfirmReject, db: Session = Depends(get_db)):
    h = db.query(HazardEvent).filter(HazardEvent.id == hazard_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hazard not found")

    old_status = h.status
    h.status = "CONFIRMED"
    h.reviewed_by = payload.reviewer or "Command Centre Admin"
    h.reviewed_at = datetime.datetime.utcnow()
    h.review_notes = payload.review_notes or "Confirmed by operator"

    reroute_results = []

    # If associated with a road segment, modify road availability
    if h.affected_road_segment_id:
        seg = db.query(RoadSegment).filter(RoadSegment.segment_id == h.affected_road_segment_id).first()
        if seg:
            old_avail = seg.availability
            # If block_road is true or hazard is blocked_road / flood_water
            if payload.block_road or h.hazard_type in ["blocked_road", "flood_water", "damaged_structure"]:
                seg.availability = "BLOCKED"
                seg.risk_score = 1.0
            else:
                seg.availability = "RISKY"
                seg.risk_score = max(seg.risk_score, 0.75)
            seg.updated_at = datetime.datetime.utcnow()

            # Trigger dynamic re-routing evaluation
            reroute_results = DynamicReroutingService.evaluate_and_reroute_segment(
                db=db,
                affected_segment_id=seg.segment_id,
                reason=f"Road {seg.segment_id} ({seg.name}) marked {seg.availability} due to confirmed {h.hazard_type.replace('_', ' ')}."
            )

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor=payload.reviewer or "Command Centre Admin",
        action="CONFIRM_HAZARD",
        entity_type="HazardEvent",
        entity_id=hazard_id,
        old_state=json.dumps({"status": old_status}),
        new_state=json.dumps({"status": "CONFIRMED", "affected_segment": h.affected_road_segment_id}),
        justification=payload.review_notes or "Operator validation"
    )
    db.add(audit)
    db.commit()
    manager.broadcast_sync("HAZARD_CONFIRMED", {"id": hazard_id, "reroutes": len(reroute_results)})

    return {
        "status": "success",
        "message": f"Hazard {hazard_id} confirmed.",
        "hazard": h.id,
        "affected_segment": h.affected_road_segment_id,
        "dynamic_rerouting_triggered": len(reroute_results) > 0,
        "reroute_details": reroute_results
    }

@router.put("/{hazard_id}/reject")
def reject_hazard(hazard_id: str, payload: HazardConfirmReject, db: Session = Depends(get_db)):
    h = db.query(HazardEvent).filter(HazardEvent.id == hazard_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hazard not found")

    old_status = h.status
    h.status = "REJECTED"
    h.reviewed_by = payload.reviewer or "Command Centre Admin"
    h.reviewed_at = datetime.datetime.utcnow()
    h.review_notes = payload.review_notes or "False positive / rejected"

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor=payload.reviewer or "Command Centre Admin",
        action="REJECT_HAZARD",
        entity_type="HazardEvent",
        entity_id=hazard_id,
        old_state=json.dumps({"status": old_status}),
        new_state=json.dumps({"status": "REJECTED"}),
        justification=payload.review_notes or "Operator marked as false positive"
    )
    db.add(audit)
    db.commit()
    manager.broadcast_sync("HAZARD_REJECTED", {"id": hazard_id})

    return {"status": "success", "message": f"Hazard {hazard_id} marked as REJECTED."}

@router.post("/road-impact")
def assess_hazard_road_impact(
    payload: dict,
    db: Session = Depends(get_db)
):
    from backend.app.models.models import Mission, RoutePlan
    segment_id = payload.get("segment_id")
    hazard_type = payload.get("hazard_type", "flooded_road")
    confidence = float(payload.get("confidence", 0.9))

    if not segment_id:
        raise HTTPException(status_code=400, detail="segment_id is required.")

    road = db.query(RoadSegment).filter(RoadSegment.segment_id == segment_id).first()
    if not road:
        raise HTTPException(status_code=404, detail="Road segment not found.")

    is_impassable = confidence >= 0.75 and any(k in hazard_type.lower() for k in ["flood", "block", "collapse", "debris"])
    affected_missions = db.query(Mission).filter(Mission.status.in_(["IN_PROGRESS", "ASSIGNED"])).all()

    impacted_missions = []
    for m in affected_missions:
        if m.route_id:
            rp = db.query(RoutePlan).filter(RoutePlan.route_id == m.route_id).first()
            if rp and segment_id in (rp.segment_ids or ""):
                impacted_missions.append(m.mission_id)

    return {
        "segment_id": segment_id,
        "segment_name": road.name,
        "hazard_type": hazard_type,
        "confidence": confidence,
        "impassable": is_impassable,
        "recommended_status": "BLOCKED" if is_impassable else "WARNING",
        "impacted_active_missions": impacted_missions,
        "requires_operator_confirmation": confidence < 0.8
    }
