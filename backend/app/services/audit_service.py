import json
import uuid
import datetime
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import AuditRecord

class AuditService:
    @classmethod
    def log(
        cls,
        db: Session,
        action: str,
        entity_type: str,
        entity_id: str,
        old_state: Optional[Any] = None,
        new_state: Optional[Any] = None,
        actor: str = "Command Centre Operator",
        justification: str = ""
    ) -> AuditRecord:
        record_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
        
        old_str = json.dumps(old_state) if isinstance(old_state, (dict, list)) else str(old_state or "{}")
        new_str = json.dumps(new_state) if isinstance(new_state, (dict, list)) else str(new_state or "{}")

        record = AuditRecord(
            record_id=record_id,
            timestamp=datetime.datetime.utcnow(),
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_state=old_str,
            new_state=new_str,
            justification=justification
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
