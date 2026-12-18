import uuid
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import Supply
from backend.app.schemas.schemas import SupplyCreate, SupplyResponse
from backend.app.services.geocoding_service import GeocodingService

router = APIRouter(prefix="/api/supplies", tags=["Supplies"])

@router.get("", response_model=List[SupplyResponse])
def list_supplies(
    item_type: Optional[str] = None,
    availability_status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Supply)
    if item_type:
        query = query.filter(Supply.item_type == item_type)
    if availability_status:
        query = query.filter(Supply.availability_status == availability_status)
    return query.order_by(Supply.name.asc()).all()

@router.post("", response_model=SupplyResponse)
def create_supply(payload: SupplyCreate, db: Session = Depends(get_db)):
    sid = payload.supply_id or f"SUP-{uuid.uuid4().hex[:8].upper()}"
    lat, lng = GeocodingService.resolve_entity_coordinates(
        db, payload.warehouse_location, payload.latitude, payload.longitude, ["Central Depot", "Central Depot A"]
    )
    s = Supply(
        supply_id=sid,
        item_type=payload.item_type,
        name=payload.name,
        quantity=payload.quantity,
        unit=payload.unit,
        warehouse_location=payload.warehouse_location or "Central Depot",
        latitude=lat,
        longitude=lng,
        expiry_date=payload.expiry_date,
        availability_status=payload.availability_status,
        updated_at=datetime.datetime.utcnow()
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s

@router.put("/{supply_id}", response_model=SupplyResponse)
def update_supply(
    supply_id: str,
    payload: SupplyCreate,
    db: Session = Depends(get_db)
):
    s = db.query(Supply).filter(Supply.supply_id == supply_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Supply item not found")

    s.item_type = payload.item_type
    s.name = payload.name
    s.quantity = payload.quantity
    s.unit = payload.unit
    s.warehouse_location = payload.warehouse_location or s.warehouse_location
    s.latitude = payload.latitude
    s.longitude = payload.longitude
    s.expiry_date = payload.expiry_date
    s.availability_status = payload.availability_status
    s.updated_at = datetime.datetime.utcnow()

    db.commit()
    db.refresh(s)
    return s
