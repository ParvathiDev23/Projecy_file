import json
import uuid
import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import RoutePlan, Mission, RoadSegment, AlertItem, AuditRecord
from backend.app.routing.engine import RoutingEngine
from backend.app.services.safety_engine import SafetyEngine

class DynamicReroutingService:
    """
    Dynamic Re-routing Service (IEEE Sections III-D, IV-B, VI-C).
    Continuously monitors road network availability against all active relief missions.
    When a road segment is compromised (BLOCKED or high risk), invalidates the affected route,
    computes an alternative path, verifies deterministic safety rules, updates the mission,
    creates audit records, and dispatches high-priority command-centre alerts.
    """

    @classmethod
    def evaluate_and_reroute_segment(
        cls,
        db: Session,
        affected_segment_id: str,
        reason: str = "Road segment marked BLOCKED due to confirmed hazard"
    ) -> List[Dict[str, Any]]:
        results = []

        # Find all active missions
        active_missions = db.query(Mission).filter(
            Mission.status.in_(["ASSIGNED", "IN_PROGRESS", "PENDING"])
        ).all()

        for mission in active_missions:
            if not mission.route_id:
                continue

            current_route = db.query(RoutePlan).filter(
                RoutePlan.route_id == mission.route_id,
                RoutePlan.status == "ACTIVE"
            ).first()

            if not current_route:
                continue

            try:
                segments = json.loads(current_route.segment_ids) if isinstance(current_route.segment_ids, str) else current_route.segment_ids
            except Exception:
                segments = []

            # If the current route traverses the affected segment
            if affected_segment_id in segments:
                reroute_result = cls.trigger_reroute_for_mission(
                    db=db,
                    mission=mission,
                    current_route=current_route,
                    reason=reason
                )
                results.append(reroute_result)

        return results

    @classmethod
    def trigger_reroute_for_mission(
        cls,
        db: Session,
        mission: Mission,
        current_route: RoutePlan,
        reason: str
    ) -> Dict[str, Any]:
        # 1. Mark current route as INVALIDATED
        current_route.status = "INVALIDATED"
        current_route.invalidation_reason = reason
        db.commit()

        # 2. Find alternative route using current road availability
        new_route = RoutingEngine.generate_route_plan(
            db=db,
            origin_name=current_route.origin_name,
            origin_lat=current_route.origin_lat,
            origin_lng=current_route.origin_lng,
            destination_name=current_route.destination_name,
            destination_lat=current_route.destination_lat,
            destination_lng=current_route.destination_lng,
            mission_id=mission.mission_id,
            route_type="RISK_AWARE"
        )

        new_route.previous_route_id = current_route.route_id
        db.commit()

        # 3. Calculate deltas
        old_dist = current_route.total_distance_km
        new_dist = new_route.total_distance_km
        dist_delta = round(new_dist - old_dist, 2)

        old_time = current_route.estimated_time_min
        new_time = new_route.estimated_time_min
        time_delta = round(new_time - old_time, 1)

        old_risk = current_route.total_risk_score
        new_risk = new_route.total_risk_score
        risk_delta = round(new_risk - old_risk, 3)

        # 4. Safety Validation on new route
        safety_check = SafetyEngine.validate_mission_deployment(
            db=db,
            mission=mission,
            route=new_route,
            vehicle_id=mission.assigned_vehicle_id
        )

        # 5. Update Mission state
        mission.route_id = new_route.route_id
        mission.status = "REASSIGNED" if mission.status == "IN_PROGRESS" else mission.status
        mission.progress_notes = f"Dynamic re-routing executed: {reason}. ETA changed from {old_time}m to {new_time}m."
        db.commit()

        # 6. Create high-priority Alert
        alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
        alert_msg = f"Mission '{mission.title}' route updated: {reason}. Previous ETA: {old_time}m, New ETA: {new_time}m (Diff: {time_delta:+0.1f}m, Distance: {dist_delta:+0.2f}km)."
        alert = AlertItem(
            alert_id=alert_id,
            alert_type="ROUTE_INVALIDATED",
            severity="CRITICAL",
            title=f"ROUTE UPDATED: {mission.title}",
            message=alert_msg,
            related_entity_type="Mission",
            related_entity_id=mission.mission_id,
            action_url=f"/missions/{mission.mission_id}"
        )
        db.add(alert)

        # 7. Audit log
        audit = AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="Autonomous Dynamic Re-routing Engine",
            action="DYNAMIC_REROUTE",
            entity_type="Mission",
            entity_id=mission.mission_id,
            old_state=json.dumps({"route_id": current_route.route_id, "distance": old_dist, "time": old_time}),
            new_state=json.dumps({"route_id": new_route.route_id, "distance": new_dist, "time": new_time, "reason": reason}),
            justification=reason
        )
        db.add(audit)
        db.commit()

        return {
            "triggered": True,
            "mission_id": mission.mission_id,
            "previous_route_id": current_route.route_id,
            "new_route_id": new_route.route_id,
            "reason_for_change": reason,
            "previous_eta_min": old_time,
            "new_eta_min": new_time,
            "time_delta_min": time_delta,
            "previous_distance_km": old_dist,
            "new_distance_km": new_dist,
            "distance_delta_km": dist_delta,
            "risk_delta": risk_delta,
            "safety_validation": safety_check
        }
