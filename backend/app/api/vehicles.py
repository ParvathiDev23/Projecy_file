import uuid
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import Vehicle, AuditRecord
from backend.app.schemas.schemas import VehicleCreate, VehicleResponse
from backend.app.services.geocoding_service import GeocodingService

router = APIRouter(prefix="/api/vehicles", tags=["Vehicles"])

@router.get("", response_model=List[VehicleResponse])
def list_vehicles(
    availability: Optional[str] = None,
    vehicle_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Vehicle)
    if availability:
        query = query.filter(Vehicle.availability == availability)
    if vehicle_type:
        query = query.filter(Vehicle.vehicle_type == vehicle_type)
    return query.order_by(Vehicle.vehicle_name.asc()).all()

@router.post("", response_model=VehicleResponse)
def create_vehicle(payload: VehicleCreate, db: Session = Depends(get_db)):
    vid = payload.vehicle_id or f"VEH-{uuid.uuid4().hex[:8].upper()}"
    lat, lng = GeocodingService.resolve_entity_coordinates(
        db, payload.current_location, payload.latitude, payload.longitude, ["Central Logistics Hub"]
    )
    v = Vehicle(
        vehicle_id=vid,
        vehicle_name=payload.vehicle_name,
        vehicle_type=payload.vehicle_type,
        capacity_tonnes=payload.capacity_tonnes,
        current_location=payload.current_location or "Central Logistics Hub",
        latitude=lat,
        longitude=lng,
        fuel_level=payload.fuel_level,
        availability=payload.availability,
        updated_at=datetime.datetime.utcnow()
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return v

@router.put("/{vehicle_id}", response_model=VehicleResponse)
def update_vehicle(
    vehicle_id: str,
    payload: VehicleCreate,
    db: Session = Depends(get_db)
):
    v = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    v.vehicle_name = payload.vehicle_name
    v.vehicle_type = payload.vehicle_type
    v.capacity_tonnes = payload.capacity_tonnes
    v.current_location = payload.current_location or v.current_location
    v.latitude = payload.latitude
    v.longitude = payload.longitude
    v.fuel_level = payload.fuel_level
    v.availability = payload.availability
    v.updated_at = datetime.datetime.utcnow()

    db.commit()
    db.refresh(v)
    return v
