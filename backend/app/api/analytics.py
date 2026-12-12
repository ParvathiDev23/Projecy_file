from typing import Dict, Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import (
    DisasterEvent,
    Mission,
    HazardEvent,
    RoadSegment,
    Vehicle,
    Volunteer,
    RoutePlan,
    SyncEvent,
    AuditRecord
)

router = APIRouter(prefix="/api/analytics", tags=["Operational Analytics"])

@router.get("")
def get_analytics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    # Missions
    total_missions = db.query(Mission).count()
    completed_missions = db.query(Mission).filter(Mission.status == "COMPLETED").count()
    active_missions = db.query(Mission).filter(Mission.status.in_(["IN_PROGRESS", "ASSIGNED"])).count()
    reassigned_missions = db.query(Mission).filter(Mission.status == "REASSIGNED").count()
    completion_rate = round((completed_missions / total_missions * 100), 1) if total_missions > 0 else 0.0

    # Hazards
    total_hazards = db.query(HazardEvent).count()
    confirmed_hazards = db.query(HazardEvent).filter(HazardEvent.status == "CONFIRMED").count()
    rejected_hazards = db.query(HazardEvent).filter(HazardEvent.status == "REJECTED").count()
    unconfirmed_hazards = db.query(HazardEvent).filter(HazardEvent.status == "UNCONFIRMED").count()
    ai_hazards = db.query(HazardEvent).filter(HazardEvent.source == "AI detection").count()
    confirmation_rate = round((confirmed_hazards / (confirmed_hazards + rejected_hazards) * 100), 1) if (confirmed_hazards + rejected_hazards) > 0 else 0.0

    # Roads
    total_segments = db.query(RoadSegment).count()
    blocked_segments = db.query(RoadSegment).filter(RoadSegment.availability == "BLOCKED").count()
    risky_segments = db.query(RoadSegment).filter(RoadSegment.availability == "RISKY").count()
    open_segments = db.query(RoadSegment).filter(RoadSegment.availability == "OPEN").count()

    # Routes
    total_routes = db.query(RoutePlan).count()
    invalidated_routes = db.query(RoutePlan).filter(RoutePlan.status == "INVALIDATED").count()
    routes = db.query(RoutePlan).filter(RoutePlan.total_distance_km < 900.0).all()
    avg_distance = round(sum(r.total_distance_km for r in routes) / len(routes), 2) if routes else 0.0
    avg_eta = round(sum(r.estimated_time_min for r in routes) / len(routes), 1) if routes else 0.0

    # Resources
    total_vehicles = db.query(Vehicle).count()
    assigned_vehicles = db.query(Vehicle).filter(Vehicle.availability == "ASSIGNED").count()
    vehicle_utilization = round((assigned_vehicles / total_vehicles * 100), 1) if total_vehicles > 0 else 0.0

    total_volunteers = db.query(Volunteer).count()
    assigned_volunteers = db.query(Volunteer).filter(Volunteer.availability == "ASSIGNED").count()
    volunteer_utilization = round((assigned_volunteers / total_volunteers * 100), 1) if total_volunteers > 0 else 0.0

    # Sync
    total_sync_events = db.query(SyncEvent).count()
    pending_sync = db.query(SyncEvent).filter(SyncEvent.synchronization_status == "PENDING").count()
    conflict_sync = db.query(SyncEvent).filter(SyncEvent.synchronization_status == "CONFLICT").count()

    return {
        "missions": {
            "total": total_missions,
            "completed": completed_missions,
            "active": active_missions,
            "reassigned": reassigned_missions,
            "completion_rate_percent": completion_rate
        },
        "hazards": {
            "total": total_hazards,
            "confirmed": confirmed_hazards,
            "rejected": rejected_hazards,
            "unconfirmed": unconfirmed_hazards,
            "ai_detected": ai_hazards,
            "confirmation_rate_percent": confirmation_rate
        },
        "roads": {
            "total": total_segments,
            "blocked": blocked_segments,
            "risky": risky_segments,
            "open": open_segments
        },
        "routes": {
            "total_generated": total_routes,
            "invalidated_due_to_hazards": invalidated_routes,
            "average_distance_km": avg_distance,
            "average_eta_min": avg_eta
        },
        "resources": {
            "total_vehicles": total_vehicles,
            "assigned_vehicles": assigned_vehicles,
            "vehicle_utilization_percent": vehicle_utilization,
            "total_volunteers": total_volunteers,
            "assigned_volunteers": assigned_volunteers,
            "volunteer_utilization_percent": volunteer_utilization
        },
        "edge_sync": {
            "total_events": total_sync_events,
            "pending_events": pending_sync,
            "conflicts": conflict_sync
        }
    }
