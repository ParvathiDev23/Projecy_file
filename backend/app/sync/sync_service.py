import json
import uuid
import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import SyncEvent, Mission, HazardEvent, RoadSegment, Volunteer, AuditRecord

class SyncService:
    """
    Resilient Edge Data Synchronization Service (IEEE Section III-C, IV-E, V-C).
    Tolerates network partitions and intermittent field connectivity by queueing
    operational events in an append-oriented log, reconciling conflicts using logical timestamps,
    and routing safety-critical discrepancies to explicit human verification.
    """

    @classmethod
    def get_sync_status(cls, db: Session) -> Dict[str, Any]:
        total = db.query(SyncEvent).count()
        synced = db.query(SyncEvent).filter(SyncEvent.synchronization_status == "SYNCED").count()
        pending = db.query(SyncEvent).filter(SyncEvent.synchronization_status == "PENDING").count()
        conflicts = db.query(SyncEvent).filter(SyncEvent.synchronization_status == "CONFLICT").count()
        failed = db.query(SyncEvent).filter(SyncEvent.synchronization_status == "FAILED").count()

        return {
            "is_online": True, # Backend server is accessible
            "total_events": total,
            "synced_count": synced,
            "pending_count": pending,
            "conflict_count": conflicts,
            "failed_count": failed,
            "last_sync_timestamp": datetime.datetime.utcnow().isoformat()
        }

    @classmethod
    def record_local_event(
        cls,
        db: Session,
        device_id: str,
        logical_timestamp: int,
        entity_type: str,
        entity_id: str,
        action: str,
        payload: Dict[str, Any],
        status: str = "PENDING"
    ) -> SyncEvent:
        event = SyncEvent(
            event_id=f"SYNC-{uuid.uuid4().hex[:8].upper()}",
            device_id=device_id,
            logical_timestamp=logical_timestamp,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            payload=json.dumps(payload),
            synchronization_status=status
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    @classmethod
    def process_sync_batch(cls, db: Session, events_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        synced_count = 0
        conflict_count = 0
        created_events = []

        for item in events_data:
            device_id = item.get("device_id", "FIELD-DEVICE")
            ts = item.get("logical_timestamp", 1)
            etype = item.get("entity_type", "")
            eid = item.get("entity_id", "")
            action = item.get("action", "UPDATE")
            payload = item.get("payload", {})

            # Check if conflicting event exists
            existing_event = db.query(SyncEvent).filter(
                SyncEvent.entity_type == etype,
                SyncEvent.entity_id == eid
            ).order_by(SyncEvent.logical_timestamp.desc()).first()

            status = "SYNCED"
            conflict_reason = None

            if existing_event and existing_event.logical_timestamp > ts:
                # Potential conflict: incoming event has older timestamp
                # If safety critical, mark as CONFLICT
                if etype in ["RoadSegment", "HazardEvent"]:
                    status = "CONFLICT"
                    conflict_reason = f"Incoming timestamp ({ts}) older than existing cloud timestamp ({existing_event.logical_timestamp}). Critical safety entity requires operator review."
                    conflict_count += 1
                else:
                    # Cloud state wins for non-safety updates
                    status = "SYNCED"
                    synced_count += 1
            else:
                # Apply payload to DB entity
                cls._apply_sync_payload(db, etype, eid, payload)
                synced_count += 1

            sync_rec = SyncEvent(
                event_id=f"SYNC-{uuid.uuid4().hex[:8].upper()}",
                device_id=device_id,
                logical_timestamp=ts,
                entity_type=etype,
                entity_id=eid,
                action=action,
                payload=json.dumps(payload),
                synchronization_status=status,
                conflict_reason=conflict_reason
            )
            db.add(sync_rec)
            created_events.append(sync_rec)

        db.commit()
        return {
            "processed": len(events_data),
            "synced": synced_count,
            "conflicts": conflict_count
        }

    @classmethod
    def _apply_sync_payload(cls, db: Session, entity_type: str, entity_id: str, payload: Dict[str, Any]):
        try:
            if entity_type == "Mission":
                m = db.query(Mission).filter(Mission.mission_id == entity_id).first()
                if m:
                    if "status" in payload:
                        m.status = payload["status"]
                    if "progress_notes" in payload:
                        m.progress_notes = payload["progress_notes"]
            elif entity_type == "HazardEvent":
                h = db.query(HazardEvent).filter(HazardEvent.id == entity_id).first()
                if h and "status" in payload:
                    h.status = payload["status"]
            elif entity_type == "Volunteer":
                v = db.query(Volunteer).filter(Volunteer.volunteer_id == entity_id).first()
                if v and "availability" in payload:
                    v.availability = payload["availability"]
        except Exception:
            pass

    @classmethod
    def resolve_conflict(cls, db: Session, event_id: str, resolution: str, merged_payload: Optional[Dict[str, Any]] = None) -> SyncEvent:
        event = db.query(SyncEvent).filter(SyncEvent.event_id == event_id).first()
        if not event:
            raise ValueError(f"SyncEvent '{event_id}' not found")

        if resolution == "ACCEPT_REMOTE" or resolution == "MANUAL_MERGE":
            target_payload = merged_payload or (json.loads(event.payload) if isinstance(event.payload, str) else event.payload)
            cls._apply_sync_payload(db, event.entity_type, event.entity_id, target_payload)

        event.synchronization_status = "SYNCED"
        event.conflict_reason = f"Resolved via {resolution}"
        event.resolved_at = datetime.datetime.utcnow()

        # Audit
        AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="Admin Operator",
            action="RESOLVE_SYNC_CONFLICT",
            entity_type="SyncEvent",
            entity_id=event_id,
            old_state=json.dumps({"status": "CONFLICT"}),
            new_state=json.dumps({"status": "SYNCED", "resolution": resolution}),
            justification=f"Conflict resolved by administrator ({resolution})"
        )

        db.commit()
        db.refresh(event)
        return event
