import json
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import AuditRecord
from backend.app.schemas.schemas import AuditResponse

router = APIRouter(prefix="/api/audit", tags=["Audit Log"])

@router.get("", response_model=List[AuditResponse])
def list_audit_records(
    entity_type: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = Query(100, le=500),
    db: Session = Depends(get_db)
):
    query = db.query(AuditRecord)
    if entity_type:
        query = query.filter(AuditRecord.entity_type == entity_type)
    if action:
        query = query.filter(AuditRecord.action == action)
    records = query.order_by(AuditRecord.timestamp.desc()).limit(limit).all()

    results = []
    for r in records:
        try:
            old_s = json.loads(r.old_state) if isinstance(r.old_state, str) else r.old_state
        except Exception:
            old_s = {"raw": r.old_state}
        try:
            new_s = json.loads(r.new_state) if isinstance(r.new_state, str) else r.new_state
        except Exception:
            new_s = {"raw": r.new_state}

        results.append(AuditResponse(
            record_id=r.record_id,
            timestamp=r.timestamp,
            actor=r.actor,
            action=r.action,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            old_state=old_s,
            new_state=new_s,
            justification=r.justification or ""
        ))
    return results
