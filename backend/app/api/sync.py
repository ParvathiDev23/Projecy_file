import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import SyncEvent
from backend.app.schemas.schemas import (
    SyncBatchRequest,
    SyncResolveRequest,
    SyncEventResponse
)
from backend.app.sync.sync_service import SyncService

router = APIRouter(prefix="/api/sync", tags=["Offline Edge Synchronization"])

@router.get("/status")
def get_sync_status(db: Session = Depends(get_db)):
    return SyncService.get_sync_status(db)

@router.get("/events", response_model=List[SyncEventResponse])
def list_sync_events(
    status: Optional[str] = None,
    device_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(SyncEvent)
    if status:
        query = query.filter(SyncEvent.synchronization_status == status)
    if device_id:
        query = query.filter(SyncEvent.device_id == device_id)
    events = query.order_by(SyncEvent.created_at.desc()).limit(100).all()

    results = []
    for e in events:
        try:
            payload = json.loads(e.payload) if isinstance(e.payload, str) else e.payload
        except Exception:
            payload = {}

        results.append(SyncEventResponse(
            event_id=e.event_id,
            device_id=e.device_id,
            logical_timestamp=e.logical_timestamp,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            action=e.action,
            payload=payload,
            synchronization_status=e.synchronization_status,
            conflict_reason=e.conflict_reason,
            resolved_at=e.resolved_at,
            created_at=e.created_at
        ))
    return results

@router.post("")
def process_sync_batch(payload: SyncBatchRequest, db: Session = Depends(get_db)):
    events_data = [e.dict() for e in payload.events]
    res = SyncService.process_sync_batch(db, events_data)
    return res

@router.post("/resolve")
def resolve_conflict(payload: SyncResolveRequest, db: Session = Depends(get_db)):
    try:
        resolved = SyncService.resolve_conflict(
            db=db,
            event_id=payload.event_id,
            resolution=payload.resolution,
            merged_payload=payload.merged_payload
        )
        return {
            "status": "success",
            "message": f"Conflict for event {payload.event_id} resolved via {payload.resolution}.",
            "event_id": resolved.event_id
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
