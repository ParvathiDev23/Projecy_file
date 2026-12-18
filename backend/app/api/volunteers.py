import uuid
import json
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import Volunteer, AuditRecord
from backend.app.schemas.schemas import VolunteerCreate, VolunteerResponse
from backend.app.services.geocoding_service import GeocodingService

router = APIRouter(prefix="/api/volunteers", tags=["Volunteers"])

def format_volunteer(v: Volunteer) -> VolunteerResponse:
    try:
        skills = json.loads(v.skills) if isinstance(v.skills, str) else v.skills
    except Exception:
        skills = []
    return VolunteerResponse(
        volunteer_id=v.volunteer_id,
        name=v.name,
        phone=v.phone or "",
        skills=skills,
        current_location=v.current_location or "",
        latitude=v.latitude,
        longitude=v.longitude,
        availability=v.availability,
        current_mission_id=v.current_mission_id,
        status=v.status,
        updated_at=v.updated_at
    )

@router.get("", response_model=List[VolunteerResponse])
def list_volunteers(
    availability: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Volunteer)
    if availability:
        query = query.filter(Volunteer.availability == availability)
    return [format_volunteer(v) for v in query.order_by(Volunteer.name.asc()).all()]

@router.post("", response_model=VolunteerResponse)
def create_volunteer(payload: VolunteerCreate, db: Session = Depends(get_db)):
    vid = payload.volunteer_id or f"VOL-{uuid.uuid4().hex[:8].upper()}"
    lat, lng = GeocodingService.resolve_entity_coordinates(
        db, payload.current_location, payload.latitude, payload.longitude, ["Command Station"]
    )
    v = Volunteer(
        volunteer_id=vid,
        name=payload.name,
        phone=payload.phone or "",
        skills=json.dumps(payload.skills or []),
        current_location=payload.current_location or "Command Station",
        latitude=lat,
        longitude=lng,
        availability=payload.availability,
        status=payload.status,
        updated_at=datetime.datetime.utcnow()
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return format_volunteer(v)

@router.put("/{volunteer_id}", response_model=VolunteerResponse)
def update_volunteer(
    volunteer_id: str,
    payload: VolunteerCreate,
    db: Session = Depends(get_db)
):
    v = db.query(Volunteer).filter(Volunteer.volunteer_id == volunteer_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Volunteer not found")

    v.name = payload.name
    v.phone = payload.phone or v.phone
    v.skills = json.dumps(payload.skills or [])
    v.current_location = payload.current_location or v.current_location
    v.latitude = payload.latitude
    v.longitude = payload.longitude
    v.availability = payload.availability
    v.status = payload.status
    v.updated_at = datetime.datetime.utcnow()

    db.commit()
    db.refresh(v)
    return format_volunteer(v)
