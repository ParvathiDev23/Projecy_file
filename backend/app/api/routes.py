import json
import uuid
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.database.database import get_db
from backend.app.models.models import RoutePlan, Mission, RoadSegment, AuditRecord
from backend.app.schemas.schemas import RouteGenerateRequest, RoutePlanResponse, DynamicRerouteResult
from backend.app.routing.engine import RoutingEngine
from backend.app.routing.rerouting import DynamicReroutingService
from backend.app.services.safety_engine import SafetyEngine
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/routes", tags=["Hazard-Aware Routing"])

def format_route_response(r: RoutePlan) -> RoutePlanResponse:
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

    return RoutePlanResponse(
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

@router.get("", response_model=List[RoutePlanResponse])
def list_routes(
    mission_id: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(RoutePlan)
    if mission_id:
        query = query.filter(RoutePlan.mission_id == mission_id)
    if status:
        query = query.filter(RoutePlan.status == status)
    routes = query.order_by(RoutePlan.created_at.desc()).all()
    return [format_route_response(r) for r in routes]

@router.get("/{route_id}", response_model=RoutePlanResponse)
def get_route(route_id: str, db: Session = Depends(get_db)):
    r = db.query(RoutePlan).filter(RoutePlan.route_id == route_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Route not found")
    return format_route_response(r)

@router.post("/generate", response_model=RoutePlanResponse)
def generate_route(payload: RouteGenerateRequest, db: Session = Depends(get_db)):
    """
    Computes a risk-aware path or shortest-path baseline across road network G=(V,E).
    Considers distance, travel time, and risk penalties. Blocked roads have infinite cost.
    """
    plan = RoutingEngine.generate_route_plan(
        db=db,
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lng=payload.origin_lng,
        destination_name=payload.destination_name,
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        mission_id=payload.mission_id,
        route_type=payload.route_type,
        w_distance=payload.w_distance,
        w_time=payload.w_time,
        w_risk=payload.w_risk
    )

    if payload.mission_id:
        m = db.query(Mission).filter(Mission.mission_id == payload.mission_id).first()
        if m:
            m.route_id = plan.route_id
            db.commit()

    # Audit
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Routing Engine",
        action="GENERATE_ROUTE",
        entity_type="RoutePlan",
        entity_id=plan.route_id,
        old_state="{}",
        new_state=json.dumps({"origin": plan.origin_name, "destination": plan.destination_name, "distance": plan.total_distance_km, "risk": plan.total_risk_score}),
        justification=f"Route generated using policy {payload.route_type}"
    )
    db.add(audit)
    db.commit()
    manager.broadcast_sync("ROUTE_GENERATED", {"route_id": plan.route_id})

    return format_route_response(plan)

@router.post("/recalculate")
def recalculate_route_handler(
    payload: Optional[dict] = None,
    mission_id: Optional[str] = Query(None),
    reason: Optional[str] = Query("Manual recalculation requested by operator"),
    db: Session = Depends(get_db)
):
    target_mission_id = (payload.get("mission_id") if payload else None) or mission_id
    target_reason = (payload.get("reason") if payload else None) or reason
    if not target_mission_id:
        raise HTTPException(status_code=400, detail="mission_id is required for route recalculation")
    return recalculate_route(mission_id=target_mission_id, reason=target_reason, db=db)

@router.post("/recalculate/{mission_id}")
def recalculate_route(
    mission_id: str,
    reason: Optional[str] = Query("Manual recalculation requested by operator"),
    db: Session = Depends(get_db)
):
    m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")

    current_route = None
    if m.route_id:
        current_route = db.query(RoutePlan).filter(RoutePlan.route_id == m.route_id).first()

    if not current_route:
        # Generate fresh route
        new_plan = RoutingEngine.generate_route_plan(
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
        m.route_id = new_plan.route_id
        db.commit()
        return {
            "triggered": True,
            "mission_id": m.mission_id,
            "new_route": format_route_response(new_plan),
            "reason_for_change": reason
        }

    res = DynamicReroutingService.trigger_reroute_for_mission(
        db=db,
        mission=m,
        current_route=current_route,
        reason=reason
    )
    manager.broadcast_sync("ROUTE_RECALCULATED", {"mission_id": mission_id})
    return res

@router.post("/volunteer")
def route_volunteer_endpoint(
    payload: dict,
    db: Session = Depends(get_db)
):
    from backend.app.services.volunteer_routing import HazardAwareVolunteerRoutingService
    origin_lat = payload.get("origin_lat")
    origin_lng = payload.get("origin_lng")
    dest_lat = payload.get("destination_lat")
    dest_lng = payload.get("destination_lng")
    if origin_lat is None or origin_lng is None or dest_lat is None or dest_lng is None:
        raise HTTPException(status_code=400, detail="origin_lat, origin_lng, destination_lat, destination_lng are all required")

    return HazardAwareVolunteerRoutingService.calculate_volunteer_route(
        db=db,
        volunteer_id=payload.get("volunteer_id"),
        origin_lat=float(origin_lat),
        origin_lng=float(origin_lng),
        origin_name=payload.get("origin_name", "Volunteer Origin"),
        destination_lat=float(dest_lat),
        destination_lng=float(dest_lng),
        destination_name=payload.get("destination_name", "Mission Destination"),
        mission_id=payload.get("mission_id"),
        vehicle_type=payload.get("vehicle_type")
    )

@router.post("/reroute")
def reroute_endpoint(
    payload: dict,
    db: Session = Depends(get_db)
):
    from backend.app.services.volunteer_routing import HazardAwareVolunteerRoutingService
    route_id = payload.get("route_id")
    if not route_id:
        raise HTTPException(status_code=400, detail="route_id is required")
    reason = payload.get("reason", "Road ahead is currently unsafe due to confirmed hazard")
    return HazardAwareVolunteerRoutingService.dynamic_reroute_volunteer(
        db=db,
        active_route_id=route_id,
        new_hazard_reason=reason
    )

@router.post("/validate")
def validate_route_endpoint(
    payload: dict,
    db: Session = Depends(get_db)
):
    mission_id = payload.get("mission_id")
    route_id = payload.get("route_id")
    vehicle_id = payload.get("vehicle_id")

    mission = db.query(Mission).filter(Mission.mission_id == mission_id).first() if mission_id else None
    route = db.query(RoutePlan).filter(RoutePlan.route_id == route_id).first() if route_id else None

    if not mission:
        mission = Mission(
            mission_id=f"VAL-{uuid.uuid4().hex[:6]}",
            disaster_id="DIS-TEMP",
            title="Route Validation",
            destination_name="Validation Point",
            destination_lat=11.0168,
            destination_lng=76.9558,
            priority="HIGH",
            requested_supplies="[]"
        )

    return SafetyEngine.validate_mission_deployment(
        db=db,
        mission=mission,
        route=route,
        vehicle_id=vehicle_id
    )
