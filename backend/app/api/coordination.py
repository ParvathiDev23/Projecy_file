from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import Mission, Vehicle, Volunteer
from backend.app.marl.simulation import MARLCoordinationService
from backend.app.schemas.schemas import MARLCoordinationResult

router = APIRouter(prefix="/api/coordination", tags=["AI Resource Coordination / MARL"])

@router.post("/recommend/{mission_id}", response_model=MARLCoordinationResult)
def get_marl_recommendation(
    mission_id: str,
    w_time: float = Query(1.0),
    w_safety: float = Query(2.5),
    w_utilization: float = Query(1.5),
    w_completion: float = Query(4.0),
    db: Session = Depends(get_db)
):
    """
    Executes the multi-agent cooperative policy recommendation based on the IEEE paper formulation:
    R = w_time * R_time + w_safety * R_safety + w_utilization * R_utilization + w_completion * R_completion
    Requires real operational missions, vehicles, and volunteers to exist in the database.
    """
    mission = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="No coordination task available. Mission not found.")

    avail_vehicles = db.query(Vehicle).filter(Vehicle.availability.in_(["AVAILABLE", "ASSIGNED"])).count()
    avail_volunteers = db.query(Volunteer).filter(Volunteer.availability.in_(["AVAILABLE", "ASSIGNED"])).count()

    if avail_vehicles == 0 and avail_volunteers == 0:
        raise HTTPException(status_code=400, detail="No coordination task available. No field vehicles or volunteer units are registered.")

    res = MARLCoordinationService.coordinate_mission(
        db=db,
        mission_id=mission_id,
        w_time=w_time,
        w_safety=w_safety,
        w_utilization=w_utilization,
        w_completion=w_completion
    )
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res

@router.get("/status")
def get_coordination_status(db: Session = Depends(get_db)):
    pending_missions = db.query(Mission).filter(Mission.status == "PENDING").count()
    avail_vehicles = db.query(Vehicle).filter(Vehicle.availability == "AVAILABLE").count()
    avail_volunteers = db.query(Volunteer).filter(Volunteer.availability == "AVAILABLE").count()

    has_tasks = pending_missions > 0 and (avail_vehicles > 0 or avail_volunteers > 0)
    return {
        "coordination_available": has_tasks,
        "message": "Coordination tasks ready for optimization." if has_tasks else "No coordination task available.",
        "pending_missions_count": pending_missions,
        "available_vehicles_count": avail_vehicles,
        "available_volunteers_count": avail_volunteers
    }
