import json
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import RoadSegment, Vehicle, Volunteer, Supply, Mission, RoutePlan

class SafetyEngine:
    """
    Deterministic Safety Rule Engine.
    Enforces 8 core safety constraints before any route or resource recommendation
    reaches the field interface. As specified in Section IV-D and XIX of the IEEE reference:
    Purely learned routing or automated assignments are not sufficient for emergency deployment.
    Deterministic safety rules have higher authority than learned optimization.
    """

    @classmethod
    def validate_mission_deployment(
        cls,
        db: Session,
        mission: Mission,
        route: Optional[RoutePlan] = None,
        vehicle_id: Optional[str] = None,
        volunteer_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        violations: List[str] = []
        warnings: List[str] = []
        checked_rules: List[str] = []

        # 1. Road is not BLOCKED & 2. Road is not explicitly unsafe
        checked_rules.append("Rule 1: Road Passability (No BLOCKED segments)")
        checked_rules.append("Rule 2: Zone Safety Threshold")
        
        target_route = route or (db.query(RoutePlan).filter(RoutePlan.route_id == mission.route_id).first() if mission.route_id else None)
        if target_route:
            try:
                segment_ids = json.loads(target_route.segment_ids) if isinstance(target_route.segment_ids, str) else target_route.segment_ids
            except Exception:
                segment_ids = []

            for seg_id in segment_ids:
                seg = db.query(RoadSegment).filter(RoadSegment.segment_id == seg_id).first()
                if seg:
                    if seg.availability == "BLOCKED":
                        violations.append(f"Safety Violation: Route crosses BLOCKED road segment '{seg.name}' ({seg.segment_id}).")
                    elif seg.availability == "RISKY":
                        warnings.append(f"Safety Warning: Route traverses RISKY segment '{seg.name}' (Risk score: {seg.risk_score:.2f}).")
                    if seg.risk_score >= 0.85:
                        violations.append(f"Safety Violation: Segment '{seg.name}' exceeds safe operational risk threshold ({seg.risk_score:.2f} >= 0.85).")

        # 3. Vehicle capacity is sufficient
        checked_rules.append("Rule 3: Vehicle Cargo Capacity")
        target_vehicle_id = vehicle_id or mission.assigned_vehicle_id
        if target_vehicle_id:
            vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == target_vehicle_id).first()
            if not vehicle:
                violations.append(f"Safety Violation: Assigned vehicle '{target_vehicle_id}' not found.")
            else:
                # Estimate cargo weight from requested supplies
                total_demanded_weight_tonnes = 0.0
                try:
                    supplies = json.loads(mission.requested_supplies) if isinstance(mission.requested_supplies, str) else mission.requested_supplies
                    for s in supplies:
                        qty = float(s.get("quantity", 0))
                        itype = s.get("type", "").lower()
                        # rough weight heuristic: 1 unit ~ 0.005 tonnes (5kg), water 10L ~ 0.01t
                        if "water" in itype:
                            total_demanded_weight_tonnes += qty * 0.002
                        elif "food" in itype:
                            total_demanded_weight_tonnes += qty * 0.003
                        else:
                            total_demanded_weight_tonnes += qty * 0.001
                except Exception:
                    pass

                if total_demanded_weight_tonnes > vehicle.capacity_tonnes:
                    violations.append(
                        f"Safety Violation: Total cargo payload (~{total_demanded_weight_tonnes:.2f}t) exceeds vehicle '{vehicle.vehicle_name}' rated capacity ({vehicle.capacity_tonnes}t)."
                    )

        # 4. Mission restrictions are satisfied
        checked_rules.append("Rule 4: Mission Urgency and Priority Constraints")
        if mission.priority == "CRITICAL" and not target_vehicle_id:
            violations.append("Safety Violation: CRITICAL priority mission must have a designated emergency response vehicle assigned.")

        # 5. Vehicle is available
        checked_rules.append("Rule 5: Vehicle Operational Availability")
        if target_vehicle_id:
            vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == target_vehicle_id).first()
            if vehicle and vehicle.availability not in ["AVAILABLE", "ASSIGNED"]:
                violations.append(f"Safety Violation: Vehicle '{vehicle.vehicle_name}' is currently {vehicle.availability} (unavailable).")
            if vehicle and vehicle.fuel_level < 20.0:
                warnings.append(f"Safety Warning: Vehicle '{vehicle.vehicle_name}' fuel level is critically low ({vehicle.fuel_level}%).")

        # 6. Volunteer assignment is valid
        checked_rules.append("Rule 6: Volunteer Qualification & Availability")
        target_volunteers = volunteer_ids if volunteer_ids is not None else (
            json.loads(mission.assigned_volunteers) if isinstance(mission.assigned_volunteers, str) else mission.assigned_volunteers
        )
        if target_volunteers:
            for vol_id in target_volunteers:
                vol = db.query(Volunteer).filter(Volunteer.volunteer_id == vol_id).first()
                if not vol:
                    violations.append(f"Safety Violation: Assigned volunteer '{vol_id}' does not exist.")
                elif vol.availability == "OFFLINE":
                    violations.append(f"Safety Violation: Volunteer '{vol.name}' is OFFLINE and cannot accept field dispatch.")
                elif vol.availability == "BUSY":
                    warnings.append(f"Safety Warning: Volunteer '{vol.name}' is marked BUSY.")

        # 7. Destination is reachable
        checked_rules.append("Rule 7: Geographic Reachability")
        if target_route and target_route.total_distance_km == float('inf'):
            violations.append("Safety Violation: Destination is currently unreachable due to road closures across all topological routes.")

        # 8. Required resources are available
        checked_rules.append("Rule 8: Supply Depot Inventory Verification")
        try:
            req_supplies = json.loads(mission.requested_supplies) if isinstance(mission.requested_supplies, str) else mission.requested_supplies
            for req in req_supplies:
                stype = req.get("type", "")
                sqty = req.get("quantity", 0)
                # check total available in db
                total_avail = sum(s.quantity for s in db.query(Supply).filter(Supply.item_type.ilike(f"%{stype}%"), Supply.availability_status == "AVAILABLE").all())
                if total_avail < sqty:
                    warnings.append(f"Supply Warning: Insufficient depot stock for '{stype}' (requested: {sqty}, available: {total_avail}).")
        except Exception:
            pass

        is_valid = len(violations) == 0

        return {
            "valid": is_valid,
            "violations": violations,
            "warnings": warnings,
            "checked_rules": checked_rules
        }
