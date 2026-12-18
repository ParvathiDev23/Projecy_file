import uuid
import json
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import Mission, Vehicle, Volunteer, RoutePlan, AuditRecord, AlertItem
from backend.app.schemas.schemas import (
    MissionCreate,
    MissionStatusUpdate,
    MissionAssignRequest,
    MissionResponse,
    RoutePlanResponse
)
from backend.app.routing.engine import RoutingEngine
from backend.app.services.safety_engine import SafetyEngine
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/missions", tags=["Relief Missions"])

def format_mission_response(m: Mission, db: Session) -> MissionResponse:
    try:
        supplies = json.loads(m.requested_supplies) if isinstance(m.requested_supplies, str) else m.requested_supplies
    except Exception:
        supplies = []

    try:
        vols = json.loads(m.assigned_volunteers) if isinstance(m.assigned_volunteers, str) else m.assigned_volunteers
    except Exception:
        vols = []

    route_resp = None
    if m.route_id:
        r = db.query(RoutePlan).filter(RoutePlan.route_id == m.route_id).first()
        if r:
            try:
                segs = json.loads(r.segment_ids) if isinstance(r.segment_ids, str) else r.segment_ids
            except Exception:
                segs = []
            try:
                waypoints = json.loads(r.waypoint_coordinates) if isinstance(r.waypoint_coordinates, str) else r.waypoint_coordinates
            except Exception:
                waypoints = []
            try:
                hazards = json.loads(r.affected_hazards) if isinstance(r.affected_hazards, str) else r.affected_hazards
            except Exception:
                hazards = []

            route_resp = RoutePlanResponse(
                route_id=r.route_id,
                mission_id=r.mission_id,
                origin_name=r.origin_name,
                origin_lat=r.origin_lat,
                origin_lng=r.origin_lng,
                destination_name=r.destination_name,
                destination_lat=r.destination_lat,
                destination_lng=r.destination_lng,
                segment_ids=segs,
                waypoint_coordinates=waypoints,
                total_distance_km=r.total_distance_km,
                estimated_time_min=r.estimated_time_min,
                total_risk_score=r.total_risk_score,
                status=r.status,
                route_type=r.route_type,
                invalidation_reason=r.invalidation_reason,
                previous_route_id=r.previous_route_id,
                affected_hazards=hazards,
                safety_validated=r.safety_validated,
                created_at=r.created_at
            )

    return MissionResponse(
        mission_id=m.mission_id,
        disaster_id=m.disaster_id,
        title=m.title,
        destination_name=m.destination_name,
        destination_lat=m.destination_lat,
        destination_lng=m.destination_lng,
        pickup_point_name=m.pickup_point_name,
        pickup_lat=m.pickup_lat,
        pickup_lng=m.pickup_lng,
        priority=m.priority,
        requested_supplies=supplies,
        assigned_vehicle_id=m.assigned_vehicle_id,
        assigned_volunteers=vols,
        route_id=m.route_id,
        status=m.status,
        progress_notes=m.progress_notes or "",
        created_at=m.created_at,
        updated_at=m.updated_at,
        route=route_resp
    )

@router.get("", response_model=List[MissionResponse])
def list_missions(
    status: Optional[str] = None,
    disaster_id: Optional[str] = None,
    priority: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Mission)
    if status:
        query = query.filter(Mission.status == status)
    if disaster_id:
        query = query.filter(Mission.disaster_id == disaster_id)
    if priority:
        query = query.filter(Mission.priority == priority)
    missions = query.order_by(Mission.created_at.desc()).all()
    return [format_mission_response(m, db) for m in missions]

@router.post("", response_model=MissionResponse)
def create_mission(payload: MissionCreate, db: Session = Depends(get_db)):
    mission_id = f"MIS-{uuid.uuid4().hex[:8].upper()}"

    new_mission = Mission(
        mission_id=mission_id,
        disaster_id=payload.disaster_id,
        title=payload.title,
        destination_name=payload.destination_name,
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        pickup_point_name=payload.pickup_point_name or "Supply Hub A",
        pickup_lat=payload.pickup_lat or 11.0168,
        pickup_lng=payload.pickup_lng or 76.9558,
        priority=payload.priority,
        requested_supplies=json.dumps(payload.requested_supplies or []),
        status="PENDING",
        created_at=datetime.datetime.utcnow(),
        updated_at=datetime.datetime.utcnow()
    )
    db.add(new_mission)

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Admin",
        action="CREATE_MISSION",
        entity_type="Mission",
        entity_id=mission_id,
        old_state="{}",
        new_state=json.dumps({"title": payload.title, "priority": payload.priority, "destination": payload.destination_name}),
        justification="Initial mission creation"
    )
    db.add(audit)

    db.commit()
    db.refresh(new_mission)
    manager.broadcast_sync("MISSION_CREATED", {"mission_id": mission_id})
    return format_mission_response(new_mission, db)

@router.get("/{mission_id}", response_model=MissionResponse)
def get_mission(mission_id: str, db: Session = Depends(get_db)):
    m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    return format_mission_response(m, db)

@router.post("/{mission_id}/assign")
def assign_mission_resources(
    mission_id: str,
    payload: MissionAssignRequest,
    db: Session = Depends(get_db)
):
    m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")

    old_vehicle = m.assigned_vehicle_id
    old_volunteers = m.assigned_volunteers

    # Update assigned resources
    if payload.assigned_vehicle_id:
        veh = db.query(Vehicle).filter(Vehicle.vehicle_id == payload.assigned_vehicle_id).first()
        if not veh:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        m.assigned_vehicle_id = payload.assigned_vehicle_id
        veh.availability = "ASSIGNED"
        veh.current_mission_id = mission_id

    if payload.assigned_volunteers:
        m.assigned_volunteers = json.dumps(payload.assigned_volunteers)
        for vid in payload.assigned_volunteers:
            vol = db.query(Volunteer).filter(Volunteer.volunteer_id == vid).first()
            if vol:
                vol.availability = "ASSIGNED"
                vol.current_mission_id = mission_id

    # Generate route if requested
    route_plan = None
    if payload.generate_route:
        route_plan = RoutingEngine.generate_route_plan(
            db=db,
            origin_name=m.pickup_point_name,
            origin_lat=m.pickup_lat,
            origin_lng=m.pickup_lng,
            destination_name=m.destination_name,
            destination_lat=m.destination_lat,
            destination_lng=m.destination_lng,
            mission_id=m.mission_id,
            route_type="RISK_AWARE"
        )
        m.route_id = route_plan.route_id

    # Perform safety rule engine validation
    safety_result = SafetyEngine.validate_mission_deployment(
        db=db,
        mission=m,
        route=route_plan,
        vehicle_id=payload.assigned_vehicle_id,
        volunteer_ids=payload.assigned_volunteers
    )

    if not safety_result["valid"]:
        # Do not allow dispatch if strict safety rules violated
        # We allow assignment saved with warning or rolled back
        m.status = "PENDING"
        m.progress_notes = f"Safety Engine Rejected Deployment: {'; '.join(safety_result['violations'])}"
    else:
        m.status = "ASSIGNED"
        m.progress_notes = "Resources assigned and route validated by Safety Engine."

    m.updated_at = datetime.datetime.utcnow()

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Admin",
        action="ASSIGN_MISSION_RESOURCES",
        entity_type="Mission",
        entity_id=mission_id,
        old_state=json.dumps({"vehicle": old_vehicle, "volunteers": old_volunteers}),
        new_state=json.dumps({"vehicle": m.assigned_vehicle_id, "volunteers": m.assigned_volunteers, "route_id": m.route_id}),
        justification="Resource allocation and route generation"
    )
    db.add(audit)

    db.commit()
    db.refresh(m)
    manager.broadcast_sync("MISSION_ASSIGNED", {"mission_id": mission_id})

    return {
        "status": "success",
        "mission": format_mission_response(m, db),
        "safety_validation": safety_result
    }

@router.post("/{mission_id}/reassign")
def reassign_mission(
    mission_id: str,
    payload: MissionAssignRequest,
    db: Session = Depends(get_db)
):
    m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")

    # Free old resources
    if m.assigned_vehicle_id and m.assigned_vehicle_id != payload.assigned_vehicle_id:
        old_v = db.query(Vehicle).filter(Vehicle.vehicle_id == m.assigned_vehicle_id).first()
        if old_v:
            old_v.availability = "AVAILABLE"
            old_v.current_mission_id = None

    try:
        old_vols = json.loads(m.assigned_volunteers) if isinstance(m.assigned_volunteers, str) else m.assigned_volunteers
        for vid in old_vols:
            if vid not in (payload.assigned_volunteers or []):
                vrec = db.query(Volunteer).filter(Volunteer.volunteer_id == vid).first()
                if vrec:
                    vrec.availability = "AVAILABLE"
                    vrec.current_mission_id = None
    except Exception:
        pass

    return assign_mission_resources(mission_id, payload, db)

@router.put("/{mission_id}")
def update_mission_status(
    mission_id: str,
    payload: MissionStatusUpdate,
    db: Session = Depends(get_db)
):
    m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")

    old_status = m.status
    m.status = payload.status
    if payload.progress_notes:
        m.progress_notes = payload.progress_notes
    m.updated_at = datetime.datetime.utcnow()

    # If completed or cancelled, free resources
    if payload.status in ["COMPLETED", "CANCELLED"]:
        if m.assigned_vehicle_id:
            veh = db.query(Vehicle).filter(Vehicle.vehicle_id == m.assigned_vehicle_id).first()
            if veh:
                veh.availability = "AVAILABLE"
                veh.current_mission_id = None
        try:
            vols = json.loads(m.assigned_volunteers) if isinstance(m.assigned_volunteers, str) else m.assigned_volunteers
            for vid in vols:
                vol = db.query(Volunteer).filter(Volunteer.volunteer_id == vid).first()
                if vol:
                    vol.availability = "AVAILABLE"
                    vol.current_mission_id = None
        except Exception:
            pass

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Operator / Field Volunteer",
        action="UPDATE_MISSION_STATUS",
        entity_type="Mission",
        entity_id=mission_id,
        old_state=json.dumps({"status": old_status}),
        new_state=json.dumps({"status": payload.status, "notes": payload.progress_notes}),
        justification="Operational status change"
    )
    db.add(audit)
    db.commit()
    db.refresh(m)
    manager.broadcast_sync("MISSION_UPDATED", {"mission_id": mission_id, "status": m.status})

    return format_mission_response(m, db)

@router.post("/{mission_id}/complete")
def complete_mission(mission_id: str, db: Session = Depends(get_db)):
    return update_mission_status(
        mission_id,
        MissionStatusUpdate(status="COMPLETED", progress_notes="Mission successfully completed. Relief delivered."),
        db
    )
