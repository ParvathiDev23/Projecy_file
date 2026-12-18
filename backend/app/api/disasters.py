import uuid
import json
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import DisasterEvent, HazardEvent, Mission, RoutePlan, AuditRecord, AlertItem
from backend.app.schemas.schemas import DisasterCreate, DisasterUpdate, DisasterResponse
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/disasters", tags=["Disasters"])

def _parse_json_field(raw_val, default):
    try:
        return json.loads(raw_val) if isinstance(raw_val, str) else (raw_val if raw_val is not None else default)
    except Exception:
        return default

def format_disaster_response(d: DisasterEvent) -> DisasterResponse:
    """Formats DisasterEvent ORM entity including spatial polygon and population fields."""
    return DisasterResponse(
        id=d.id,
        disaster_type=d.disaster_type,
        location_name=d.location_name,
        latitude=d.latitude,
        longitude=d.longitude,
        severity=d.severity,
        description=d.description or "",
        priority=d.priority,
        required_supplies=_parse_json_field(d.required_supplies, []),
        affected_area_km2=d.affected_area_km2 or 0.0,
        affected_polygon=_parse_json_field(d.affected_polygon, []),
        reported_population=d.reported_population or 0,
        estimated_population=d.estimated_population or 0,
        status=d.status,
        created_at=d.created_at,
        updated_at=d.updated_at,
        hazard_count=len(d.hazards),
        mission_count=len(d.missions)
    )

@router.get("", response_model=List[DisasterResponse])
def list_disasters(
    status: Optional[str] = None,
    severity: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(DisasterEvent)
    if status:
        query = query.filter(DisasterEvent.status == status)
    if severity:
        query = query.filter(DisasterEvent.severity == severity)
    disasters = query.order_by(DisasterEvent.created_at.desc()).all()
    return [format_disaster_response(d) for d in disasters]

@router.post("", response_model=DisasterResponse)
def create_disaster(payload: DisasterCreate, db: Session = Depends(get_db)):
    disaster_id = f"DIS-{uuid.uuid4().hex[:8].upper()}"
    supplies_str = json.dumps(payload.required_supplies or [])
    area_km2 = float(payload.affected_area_km2 or 0.0)
    polygon = payload.affected_polygon or []
    if area_km2 > 0 and not polygon:
        import math
        from backend.app.services.population_engine import PopulationEstimationEngine
        radius_m = math.sqrt((area_km2 * 1_000_000) / math.pi)
        polygon = PopulationEstimationEngine.generate_circle_polygon(payload.latitude, payload.longitude, radius_m)

    new_disaster = DisasterEvent(
        id=disaster_id,
        disaster_type=payload.disaster_type,
        location_name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        severity=payload.severity,
        description=payload.description or "",
        priority=payload.priority,
        required_supplies=supplies_str,
        affected_area_km2=area_km2,
        affected_polygon=json.dumps(polygon),
        reported_population=int(payload.reported_population or 0),
        estimated_population=int(payload.estimated_population or 0),
        status=payload.status,
        created_at=datetime.datetime.utcnow(),
        updated_at=datetime.datetime.utcnow()
    )
    db.add(new_disaster)

    # Create alert if CRITICAL or HIGH
    if payload.severity in ["CRITICAL", "HIGH"]:
        alert = AlertItem(
            alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            alert_type="CRITICAL_DISASTER",
            severity="CRITICAL" if payload.severity == "CRITICAL" else "WARNING",
            title=f"New {payload.severity} Disaster Registered: {payload.disaster_type}",
            message=f"{payload.disaster_type} declared at {payload.location_name}. Immediate response protocol active.",
            related_entity_type="DisasterEvent",
            related_entity_id=disaster_id,
            action_url=f"/disasters/{disaster_id}"
        )
        db.add(alert)

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Admin",
        action="CREATE_DISASTER",
        entity_type="DisasterEvent",
        entity_id=disaster_id,
        old_state="{}",
        new_state=json.dumps({"type": payload.disaster_type, "location": payload.location_name, "severity": payload.severity}),
        justification="Initial disaster registration"
    )
    db.add(audit)

    db.commit()
    db.refresh(new_disaster)
    manager.broadcast_sync("DISASTER_CREATED", {"id": disaster_id})
    return format_disaster_response(new_disaster)

@router.get("/{disaster_id}", response_model=DisasterResponse)
def get_disaster(disaster_id: str, db: Session = Depends(get_db)):
    d = db.query(DisasterEvent).filter(DisasterEvent.id == disaster_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Disaster not found")
    return format_disaster_response(d)

@router.put("/{disaster_id}", response_model=DisasterResponse)
def update_disaster(disaster_id: str, payload: DisasterUpdate, db: Session = Depends(get_db)):
    d = db.query(DisasterEvent).filter(DisasterEvent.id == disaster_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Disaster not found")

    old_state = {"status": d.status, "severity": d.severity, "priority": d.priority}

    if payload.disaster_type is not None:
        d.disaster_type = payload.disaster_type
    if payload.location_name is not None:
        d.location_name = payload.location_name
    if payload.latitude is not None:
        d.latitude = payload.latitude
    if payload.longitude is not None:
        d.longitude = payload.longitude
    if payload.severity is not None:
        d.severity = payload.severity
    if payload.description is not None:
        d.description = payload.description
    if payload.priority is not None:
        d.priority = payload.priority
    if payload.required_supplies is not None:
        d.required_supplies = json.dumps(payload.required_supplies)
    if payload.affected_area_km2 is not None:
        d.affected_area_km2 = payload.affected_area_km2
    if payload.affected_polygon is not None:
        d.affected_polygon = json.dumps(payload.affected_polygon)
    if payload.reported_population is not None:
        d.reported_population = payload.reported_population
    if payload.estimated_population is not None:
        d.estimated_population = payload.estimated_population
    if payload.status is not None:
        d.status = payload.status

    d.updated_at = datetime.datetime.utcnow()

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Admin",
        action="UPDATE_DISASTER",
        entity_type="DisasterEvent",
        entity_id=disaster_id,
        old_state=json.dumps(old_state),
        new_state=json.dumps({"status": d.status, "severity": d.severity, "priority": d.priority}),
        justification="Manual disaster status adjustment"
    )
    db.add(audit)

    db.commit()
    db.refresh(d)
    manager.broadcast_sync("DISASTER_UPDATED", {"id": disaster_id})
    return format_disaster_response(d)

@router.delete("/{disaster_id}")
def delete_disaster(disaster_id: str, db: Session = Depends(get_db)):
    d = db.query(DisasterEvent).filter(DisasterEvent.id == disaster_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Disaster not found")
    db.delete(d)
    db.commit()
    manager.broadcast_sync("DISASTER_DELETED", {"id": disaster_id})
    return {"status": "success", "message": f"Disaster {disaster_id} archived/deleted."}
