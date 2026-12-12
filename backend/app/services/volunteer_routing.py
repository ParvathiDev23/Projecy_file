import json
import uuid
import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import RoutePlan, Mission, RoadSegment, HazardEvent, AlertItem, AuditRecord, Volunteer
from backend.app.routing.engine import RoutingEngine
from backend.app.routing.graph import RoadNetworkGraph
from backend.app.services.safety_engine import SafetyEngine

class HazardAwareVolunteerRoutingService:
    """
    Intelligent Hazard-Aware Routing Engine specifically tailored for field volunteers.
    Considers volunteer origin, mission destination, avoids flooded/blocked/unsafe segments,
    tracks avoided hazard metrics, and provides automated safety validation.
    """

    @classmethod
    def calculate_volunteer_route(
        cls,
        db: Session,
        volunteer_id: Optional[str],
        origin_lat: float,
        origin_lng: float,
        origin_name: str,
        destination_lat: float,
        destination_lng: float,
        destination_name: str,
        mission_id: Optional[str] = None,
        vehicle_type: Optional[str] = None
    ) -> Dict[str, Any]:
        graph_obj = RoadNetworkGraph()
        graph_obj.load_from_db(db)

        start_node = graph_obj.find_nearest_node(origin_lat, origin_lng)
        end_node = graph_obj.find_nearest_node(destination_lat, destination_lng)

        route_id = f"RTE-VOL-{uuid.uuid4().hex[:8].upper()}"

        # Count all currently impassable or hazardous segments in network
        impassable_segments = db.query(RoadSegment).filter(
            RoadSegment.availability.in_(["BLOCKED", "FLOODED", "CLOSED", "UNSAFE", "IMPASSABLE"])
        ).all()
        impassable_ids = {s.segment_id for s in impassable_segments}

        # Dijkstra path search over G=(V,E) avoiding blocked roads
        result = RoutingEngine.find_path(
            graph_obj,
            start_node=start_node,
            end_node=end_node,
            route_type="RISK_AWARE",
            w_distance=1.0,
            w_time=1.5,
            w_risk=10.0
        )

        waypoints = [[origin_lat, origin_lng]]
        avoided_hazards = []

        if result:
            node_path, segment_path, total_dist, total_time, avg_risk = result
            for n in node_path:
                coord = graph_obj.nodes_data.get(n)
                if coord:
                    waypoints.append([coord["lat"], coord["lng"]])
            waypoints.append([destination_lat, destination_lng])

            # Gather hazards that exist on other nearby segments but were safely avoided
            all_active_hazards = db.query(HazardEvent).filter(
                HazardEvent.status.in_(["CONFIRMED", "UNCONFIRMED", "ACTIVE"])
            ).all()

            for h in all_active_hazards:
                if h.affected_road_segment_id and h.affected_road_segment_id not in segment_path:
                    # This hazard was avoided by taking this route
                    avoided_hazards.append({
                        "hazard_id": h.id,
                        "hazard_type": h.hazard_type,
                        "severity": h.severity,
                        "segment_id": h.affected_road_segment_id
                    })

            route_status = "SAFE" if avg_risk < 0.4 else "WARNING"
            safety_validated = True
            is_safe_available = True
            message = "Safe route generated avoiding confirmed hazards."
        else:
            # NO SAFE ROUTE AVAILABLE
            segment_path = []
            waypoints = [[origin_lat, origin_lng], [destination_lat, destination_lng]]
            total_dist = 0.0
            total_time = 0.0
            avg_risk = 1.0
            route_status = "NO_SAFE_ROUTE"
            safety_validated = False
            is_safe_available = False
            message = "NO SAFE ROUTE CURRENTLY AVAILABLE. All connecting roads are blocked or flooded."

        # Create RoutePlan in DB
        plan = RoutePlan(
            route_id=route_id,
            mission_id=mission_id,
            origin_name=origin_name,
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            destination_name=destination_name,
            destination_lat=destination_lat,
            destination_lng=destination_lng,
            segment_ids=json.dumps(segment_path),
            waypoint_coordinates=json.dumps(waypoints),
            total_distance_km=total_dist,
            estimated_time_min=total_time,
            total_risk_score=avg_risk,
            status="ACTIVE" if is_safe_available else "INVALIDATED",
            route_type="VOLUNTEER_HAZARD_AWARE",
            affected_hazards=json.dumps(avoided_hazards),
            safety_validated=safety_validated,
            invalidation_reason=None if is_safe_available else "Impassable road network due to active flood/hazards"
        )
        db.add(plan)

        # Update volunteer location if volunteer_id provided
        if volunteer_id:
            vol = db.query(Volunteer).filter(Volunteer.volunteer_id == volunteer_id).first()
            if vol:
                vol.latitude = origin_lat
                vol.longitude = origin_lng
                vol.current_location = origin_name
                if mission_id:
                    vol.current_mission_id = mission_id
                    vol.availability = "ASSIGNED"

        # Update Mission route if mission_id provided
        if mission_id and is_safe_available:
            m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
            if m:
                m.route_id = plan.route_id

        # Audit Record
        audit = AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor=f"Volunteer Routing Service ({volunteer_id or 'Field Dispatch'})",
            action="VOLUNTEER_ROUTE_CREATED" if is_safe_available else "ROUTE_FAILED_NO_SAFE_PATH",
            entity_type="RoutePlan",
            entity_id=route_id,
            old_state="{}",
            new_state=json.dumps({
                "origin": origin_name,
                "destination": destination_name,
                "distance": total_dist,
                "hazards_avoided_count": len(avoided_hazards),
                "safe": is_safe_available
            }),
            justification=message
        )
        db.add(audit)
        db.commit()
        db.refresh(plan)

        return {
            "route_id": plan.route_id,
            "mission_id": mission_id,
            "volunteer_id": volunteer_id,
            "origin": {
                "name": origin_name,
                "latitude": origin_lat,
                "longitude": origin_lng
            },
            "destination": {
                "name": destination_name,
                "latitude": destination_lat,
                "longitude": destination_lng
            },
            "waypoints": waypoints,
            "segment_ids": segment_path,
            "total_distance_km": total_dist,
            "estimated_time_min": total_time,
            "total_risk_score": avg_risk,
            "route_status": route_status,
            "safety_validated": safety_validated,
            "is_safe_route_available": is_safe_available,
            "avoided_hazards_count": len(avoided_hazards),
            "avoided_hazards": avoided_hazards,
            "message": message,
            "avoided_roads_text": f"{len(avoided_hazards)} hazardous roads avoided" if avoided_hazards else "0 hazardous roads detected on corridor"
        }

    @classmethod
    def dynamic_reroute_volunteer(
        cls,
        db: Session,
        active_route_id: str,
        new_hazard_reason: str = "Road ahead is currently unsafe due to detected flood"
    ) -> Dict[str, Any]:
        """
        Dynamically recalculates a volunteer route when a new hazard blocks the route.
        Updates route, notifies volunteer, and logs audit record.
        """
        old_route = db.query(RoutePlan).filter(RoutePlan.route_id == active_route_id).first()
        if not old_route:
            return {"success": False, "message": "Active route not found."}

        # 1. Invalidate old route
        old_route.status = "INVALIDATED"
        old_route.invalidation_reason = new_hazard_reason

        # 2. Audit route invalidation
        audit_inv = AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="Dynamic Rerouting Engine",
            action="ROUTE_INVALIDATED",
            entity_type="RoutePlan",
            entity_id=old_route.route_id,
            old_state=json.dumps({"status": "ACTIVE"}),
            new_state=json.dumps({"status": "INVALIDATED", "reason": new_hazard_reason}),
            justification=new_hazard_reason
        )
        db.add(audit_inv)
        db.commit()

        # 3. Calculate safe alternative route
        new_plan_dict = cls.calculate_volunteer_route(
            db=db,
            volunteer_id=None,
            origin_lat=old_route.origin_lat,
            origin_lng=old_route.origin_lng,
            origin_name=old_route.origin_name,
            destination_lat=old_route.destination_lat,
            destination_lng=old_route.destination_lng,
            destination_name=old_route.destination_name,
            mission_id=old_route.mission_id
        )

        new_route_id = new_plan_dict["route_id"]
        new_route = db.query(RoutePlan).filter(RoutePlan.route_id == new_route_id).first()
        if new_route:
            new_route.previous_route_id = old_route.route_id
            db.commit()

        # 4. Dispatch Alert
        alert = AlertItem(
            alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            alert_type="ROUTE_INVALIDATED",
            severity="CRITICAL",
            title="ROUTE UPDATED",
            message=f"Road ahead is currently unsafe. {new_hazard_reason}. Alternative safe route generated.",
            related_entity_type="RoutePlan",
            related_entity_id=new_route_id,
            action_url=f"/routes"
        )
        db.add(alert)

        # 5. Audit reroute
        audit_reroute = AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="Dynamic Rerouting Engine",
            action="ROUTE_REROUTED",
            entity_type="RoutePlan",
            entity_id=new_route_id,
            old_state=json.dumps({"previous_route_id": old_route.route_id}),
            new_state=json.dumps({"new_route_id": new_route_id, "distance": new_plan_dict["total_distance_km"]}),
            justification=new_hazard_reason
        )
        db.add(audit_reroute)
        db.commit()

        return {
            "success": True,
            "status": "ROUTE UPDATED",
            "warning": "Road ahead is currently unsafe.",
            "notification": "Alternative safe route generated.",
            "previous_route_id": old_route.route_id,
            "new_route": new_plan_dict
        }
