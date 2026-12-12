import uuid
import json
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import DisasterEvent, HazardEvent, Mission, RoutePlan, AuditRecord, AlertItem
from backend.app.schemas.schemas import DisasterCreate, DisasterUpdate, DisasterResponse

router = APIRouter(prefix="/api/disasters", tags=["Disasters"])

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

    results = []
    for d in disasters:
        try:
            supplies = json.loads(d.required_supplies) if isinstance(d.required_supplies, str) else d.required_supplies
        except Exception:
            supplies = []

        resp = DisasterResponse(
            id=d.id,
            disaster_type=d.disaster_type,
            location_name=d.location_name,
            latitude=d.latitude,
            longitude=d.longitude,
            severity=d.severity,
            description=d.description or "",
            priority=d.priority,
            required_supplies=supplies,
            status=d.status,
            created_at=d.created_at,
            updated_at=d.updated_at,
            hazard_count=len(d.hazards),
            mission_count=len(d.missions)
        )
        results.append(resp)
    return results

@router.post("", response_model=DisasterResponse)
def create_disaster(payload: DisasterCreate, db: Session = Depends(get_db)):
    disaster_id = f"DIS-{uuid.uuid4().hex[:8].upper()}"
    supplies_str = json.dumps(payload.required_supplies or [])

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

    return DisasterResponse(
        id=new_disaster.id,
        disaster_type=new_disaster.disaster_type,
        location_name=new_disaster.location_name,
        latitude=new_disaster.latitude,
        longitude=new_disaster.longitude,
        severity=new_disaster.severity,
        description=new_disaster.description or "",
        priority=new_disaster.priority,
        required_supplies=payload.required_supplies or [],
        status=new_disaster.status,
        created_at=new_disaster.created_at,
        updated_at=new_disaster.updated_at,
        hazard_count=0,
        mission_count=0
    )

@router.get("/{disaster_id}", response_model=DisasterResponse)
def get_disaster(disaster_id: str, db: Session = Depends(get_db)):
    d = db.query(DisasterEvent).filter(DisasterEvent.id == disaster_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Disaster not found")
    try:
        supplies = json.loads(d.required_supplies) if isinstance(d.required_supplies, str) else d.required_supplies
    except Exception:
        supplies = []

    return DisasterResponse(
        id=d.id,
        disaster_type=d.disaster_type,
        location_name=d.location_name,
        latitude=d.latitude,
        longitude=d.longitude,
        severity=d.severity,
        description=d.description or "",
        priority=d.priority,
        required_supplies=supplies,
        status=d.status,
        created_at=d.created_at,
        updated_at=d.updated_at,
        hazard_count=len(d.hazards),
        mission_count=len(d.missions)
    )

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

    try:
        supplies = json.loads(d.required_supplies) if isinstance(d.required_supplies, str) else d.required_supplies
    except Exception:
        supplies = []

    return DisasterResponse(
        id=d.id,
        disaster_type=d.disaster_type,
        location_name=d.location_name,
        latitude=d.latitude,
        longitude=d.longitude,
        severity=d.severity,
        description=d.description or "",
        priority=d.priority,
        required_supplies=supplies,
        status=d.status,
        created_at=d.created_at,
        updated_at=d.updated_at,
        hazard_count=len(d.hazards),
        mission_count=len(d.missions)
    )

@router.delete("/{disaster_id}")
def delete_disaster(disaster_id: str, db: Session = Depends(get_db)):
    d = db.query(DisasterEvent).filter(DisasterEvent.id == disaster_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Disaster not found")
    db.delete(d)
    db.commit()
    return {"status": "success", "message": f"Disaster {disaster_id} archived/deleted."}
