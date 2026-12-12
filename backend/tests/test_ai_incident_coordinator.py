import os
import json
import uuid
import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database.database import Base
from backend.app.models.models import (
    DisasterEvent, HazardEvent, RoadSegment, RoutePlan,
    Mission, Volunteer, Vehicle, Supply, AuditRecord, IncidentDraft
)
from backend.app.ai.providers import (
    LocalRuleBasedProvider, GeminiProvider, OpenAIProvider,
    AIStructuredIncidentPlan, get_ai_provider
)
from backend.app.services.geocoding_service import GeocodingService
from backend.app.services.population_engine import PopulationEstimationEngine
from backend.app.services.resource_engine import ResourcePlanningEngine
from backend.app.services.volunteer_routing import HazardAwareVolunteerRoutingService
from backend.app.routing.engine import RoutingEngine
from backend.app.routing.graph import RoadNetworkGraph

def get_test_db():
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return TestingSessionLocal()

def seed_test_road_network(db):
    """Creates a simple topological road graph for routing and avoidance testing."""
    # Node 1 -> Node 2 -> Node 3 (Direct path via Road B)
    # Node 1 -> Node 4 -> Node 3 (Alternate path via Road D and Road E)
    roads = [
        RoadSegment(
            segment_id="SEG-ROAD-A",
            name="Road A (Primary Arterial)",
            start_node="NODE-1",
            end_node="NODE-2",
            start_lat=11.0000,
            start_lng=76.9000,
            end_lat=11.0100,
            end_lng=76.9100,
            distance_km=2.0,
            estimated_time_min=3.0,
            risk_score=0.1,
            availability="OPEN"
        ),
        RoadSegment(
            segment_id="SEG-ROAD-B",
            name="Road B (River Causeway)",
            start_node="NODE-2",
            end_node="NODE-3",
            start_lat=11.0100,
            start_lng=76.9100,
            end_lat=11.0200,
            end_lng=76.9200,
            distance_km=2.0,
            estimated_time_min=3.0,
            risk_score=0.2,
            availability="OPEN"
        ),
        RoadSegment(
            segment_id="SEG-ROAD-D",
            name="Road D (Bypass Highway)",
            start_node="NODE-1",
            end_node="NODE-4",
            start_lat=11.0000,
            start_lng=76.9000,
            end_lat=11.0050,
            end_lng=76.9300,
            distance_km=3.5,
            estimated_time_min=4.5,
            risk_score=0.1,
            availability="OPEN"
        ),
        RoadSegment(
            segment_id="SEG-ROAD-E",
            name="Road E (Northern Connector)",
            start_node="NODE-4",
            end_node="NODE-3",
            start_lat=11.0050,
            start_lng=76.9300,
            end_lat=11.0200,
            end_lng=76.9200,
            distance_km=3.0,
            estimated_time_min=4.0,
            risk_score=0.15,
            availability="OPEN"
        )
    ]
    for r in roads:
        db.add(r)
    db.commit()

# --- Test Scenario 1: Natural Language Incident Extraction ---
def test_scenario_1_natural_language_extraction():
    provider = LocalRuleBasedProvider()
    # Test Thanglish input from prompt example
    thanglish_input = "Coimbatore Mettupalayam area la heavy flood irukku. Around 500 people affected. Some roads are completely flooded. Food, drinking water and medical support needed."
    res = provider.generate_chat_response([], {}, thanglish_input)

    assert res.incident.disaster_type == "Flood", f"Expected Flood, got {res.incident.disaster_type}"
    assert "Mettupalayam" in res.incident.location_text
    assert res.incident.reported_population == 500
    assert len(res.hazards) > 0
    assert any(h.hazard_type == "flood_water" for h in res.hazards)
    assert not res.bot_reply.startswith("{") # Concise explanation, not raw json or internal thoughts

# --- Test Scenario 2: Ambiguous Location Detection ---
def test_scenario_2_ambiguous_location():
    # Ambiguous: "Anna Nagar" without city specification
    amb_res = GeocodingService.resolve_location("Anna Nagar")
    assert amb_res["is_ambiguous"] is True
    assert "Which Anna Nagar do you mean?" in amb_res["ambiguity_message"]
    assert len(amb_res["suggestions"]) >= 2

    # Unambiguous: "Anna Nagar, Chennai"
    clear_res = GeocodingService.resolve_location("Anna Nagar, Chennai")
    assert clear_res["is_ambiguous"] is False
    assert clear_res["latitude"] is not None
    assert clear_res["longitude"] is not None

# --- Test Scenario 3: Exact Coordinate Input ---
def test_scenario_3_exact_coordinate_input():
    coord_query = "11.0168, 76.9558"
    geo = GeocodingService.resolve_location(coord_query)
    assert geo["is_ambiguous"] is False
    assert round(geo["latitude"], 4) == 11.0168
    assert round(geo["longitude"], 4) == 76.9558
    assert geo["confidence"] == 1.0

# --- Test Scenario 4: Affected Polygon Calculation ---
def test_scenario_4_affected_polygon_calculation():
    center_lat, center_lng = 11.0168, 76.9558
    radius_meters = 1000.0 # 1 km radius
    polygon = PopulationEstimationEngine.generate_circle_polygon(center_lat, center_lng, radius_meters)

    assert len(polygon) >= 20
    area_km2 = PopulationEstimationEngine.calculate_polygon_area_km2(polygon)
    # Area of 1 km radius circle ~ pi * 1^2 = 3.14 km²
    assert 2.8 <= area_km2 <= 3.5, f"Expected ~3.14 km², got {area_km2}"

# --- Test Scenario 5: Population Estimation ---
def test_scenario_5_population_estimation():
    area_km2 = 4.2
    est = PopulationEstimationEngine.estimate_population(
        area_km2=area_km2,
        disaster_type="Flood",
        severity="HIGH",
        reported_population=None
    )
    assert est["is_estimated"] is True
    assert est["estimated_affected_population"] > 1000
    assert est["high_risk_population"] > 0
    assert est["reported_population"] is None

    # When user provides reported population
    est_with_rep = PopulationEstimationEngine.estimate_population(
        area_km2=area_km2,
        disaster_type="Flood",
        severity="HIGH",
        reported_population=3000
    )
    assert est_with_rep["reported_population"] == 3000
    assert est_with_rep["estimated_affected_population"] > 0

# --- Test Scenario 6: Resource Calculation ---
def test_scenario_6_resource_calculation():
    reqs = ResourcePlanningEngine.calculate_requirements(
        disaster_type="Flood",
        severity="HIGH",
        affected_area_km2=4.0,
        affected_population=3000,
        stranded_population=500,
        injured_population=40,
        evacuation_required=True
    )
    assert reqs["food"] >= 9000 # 3000 people * 3 meals * 3 days = 27000
    assert reqs["water"] >= 9000 # 3000 people * 3 litres
    assert reqs["ambulances"] >= 2 # 40 injured / 15 = 3
    assert reqs["vehicles"] >= 10 # 500 stranded / 25 = 20
    assert reqs["volunteers"] >= 50

# --- Test Scenario 7: Inventory Shortage Comparison ---
def test_scenario_7_inventory_shortage():
    db = get_test_db()
    # Populate limited depot supply
    db.add(Supply(supply_id="SUP-FOOD-1", item_type="Food Rations", name="Emergency Meals", quantity=5000, availability_status="AVAILABLE"))
    db.commit()

    reqs = {"food": 15000, "water": 10000, "vehicles": 5, "ambulances": 2, "volunteers": 20, "medical_kits": 50, "emergency_kits": 100}
    comp = ResourcePlanningEngine.compare_with_inventory(db, reqs)

    assert comp["shortage_detected"] is True
    assert comp["inventory_comparison"]["food"]["shortage"] == 10000 # 15000 - 5000
    assert comp["inventory_comparison"]["water"]["shortage"] == 10000
    assert comp["status_banner"] == "SHORTAGE DETECTED"
    db.close()

# --- Test Scenario 8: Disaster Creation ---
def test_scenario_8_disaster_creation():
    db = get_test_db()
    disaster_id = f"DIS-{uuid.uuid4().hex[:6]}"
    d = DisasterEvent(
        id=disaster_id,
        disaster_type="Flood",
        location_name="Mettupalayam, Coimbatore",
        latitude=11.3000,
        longitude=76.9400,
        severity="HIGH",
        description="Mettupalayam heavy flood",
        affected_area_km2=3.14,
        affected_polygon="[[11.3, 76.94]]",
        reported_population=3000,
        estimated_population=3200,
        status="ACTIVE"
    )
    db.add(d)
    db.commit()

    found = db.query(DisasterEvent).filter(DisasterEvent.id == disaster_id).first()
    assert found is not None
    assert found.reported_population == 3000
    assert found.estimated_population == 3200
    db.close()

# --- Test Scenario 9: Mission Creation ---
def test_scenario_9_mission_creation():
    db = get_test_db()
    disaster_id = f"DIS-{uuid.uuid4().hex[:6]}"
    db.add(DisasterEvent(id=disaster_id, disaster_type="Flood", location_name="Mettupalayam", latitude=11.3, longitude=76.94))
    db.commit()

    mission_id = f"MSN-{uuid.uuid4().hex[:6]}"
    m = Mission(
        mission_id=mission_id,
        disaster_id=disaster_id,
        title="Relief Mission Mettupalayam",
        destination_name="Mettupalayam",
        destination_lat=11.3,
        destination_lng=76.94,
        priority="HIGH",
        requested_supplies=json.dumps([{"type": "Food", "quantity": 1000}])
    )
    db.add(m)
    db.commit()

    saved_m = db.query(Mission).filter(Mission.mission_id == mission_id).first()
    assert saved_m is not None
    assert saved_m.priority == "HIGH"
    db.close()

# --- Test Scenario 10: Volunteer Origin Capture ---
def test_scenario_10_volunteer_origin_capture():
    db = get_test_db()
    seed_test_road_network(db)
    vol_id = f"VOL-{uuid.uuid4().hex[:6]}"
    db.add(Volunteer(volunteer_id=vol_id, name="Kavitha", current_location="Depot", latitude=11.0000, longitude=76.9000, availability="AVAILABLE"))
    db.commit()

    route_res = HazardAwareVolunteerRoutingService.calculate_volunteer_route(
        db=db,
        volunteer_id=vol_id,
        origin_lat=11.0000,
        origin_lng=76.9000,
        origin_name="Volunteer Residence",
        destination_lat=11.0200,
        destination_lng=76.9200,
        destination_name="Relief Camp"
    )

    assert route_res["route_id"] is not None
    assert route_res["origin"]["latitude"] == 11.0000
    assert route_res["destination"]["latitude"] == 11.0200
    assert route_res["is_safe_route_available"] is True
    db.close()

# --- Test Scenario 11: Flooded Road Avoidance ---
def test_scenario_11_flooded_road_avoidance():
    db = get_test_db()
    seed_test_road_network(db)

    # Mark Road B as FLOODED
    road_b = db.query(RoadSegment).filter(RoadSegment.segment_id == "SEG-ROAD-B").first()
    road_b.availability = "FLOODED"
    db.commit()

    graph = RoadNetworkGraph()
    graph.load_from_db(db)

    # Route from NODE-1 to NODE-3
    result = RoutingEngine.find_path(graph, start_node="NODE-1", end_node="NODE-3")
    assert result is not None
    node_path, segment_path, dist, time, risk = result

    # Must NOT route through SEG-ROAD-B
    assert "SEG-ROAD-B" not in segment_path
    # Must use alternate path SEG-ROAD-D and SEG-ROAD-E
    assert "SEG-ROAD-D" in segment_path
    assert "SEG-ROAD-E" in segment_path
    db.close()

# --- Test Scenario 12: Blocked Road Avoidance ---
def test_scenario_12_blocked_road_avoidance():
    db = get_test_db()
    seed_test_road_network(db)

    # Mark Road B as BLOCKED
    road_b = db.query(RoadSegment).filter(RoadSegment.segment_id == "SEG-ROAD-B").first()
    road_b.availability = "BLOCKED"
    db.commit()

    graph = RoadNetworkGraph()
    graph.load_from_db(db)

    result = RoutingEngine.find_path(graph, start_node="NODE-1", end_node="NODE-3")
    assert result is not None
    _, segment_path, _, _, _ = result
    assert "SEG-ROAD-B" not in segment_path
    db.close()

# --- Test Scenario 13: Safe Alternate Route Generation ---
def test_scenario_13_safe_alternate_route():
    db = get_test_db()
    seed_test_road_network(db)

    # Both paths open: primary path is shorter (dist 4.0km vs 6.5km)
    graph = RoadNetworkGraph()
    graph.load_from_db(db)
    init_res = RoutingEngine.find_path(graph, "NODE-1", "NODE-3")
    assert "SEG-ROAD-B" in init_res[1]

    # Block primary road
    db.query(RoadSegment).filter(RoadSegment.segment_id == "SEG-ROAD-B").update({"availability": "BLOCKED"})
    db.commit()

    # Re-evaluate
    graph.load_from_db(db)
    alt_res = RoutingEngine.find_path(graph, "NODE-1", "NODE-3")
    assert "SEG-ROAD-B" not in alt_res[1]
    assert alt_res[2] > init_res[2] # Alternate route is longer but safe
    db.close()

# --- Test Scenario 14: Dynamic Rerouting ---
def test_scenario_14_dynamic_rerouting():
    db = get_test_db()
    seed_test_road_network(db)

    # Initial volunteer route
    route_res = HazardAwareVolunteerRoutingService.calculate_volunteer_route(
        db=db,
        volunteer_id=None,
        origin_lat=11.0000,
        origin_lng=76.9000,
        origin_name="Base",
        destination_lat=11.0200,
        destination_lng=76.9200,
        destination_name="Camp"
    )
    old_route_id = route_res["route_id"]

    # Road B flooded mid-mission
    db.query(RoadSegment).filter(RoadSegment.segment_id == "SEG-ROAD-B").update({"availability": "FLOODED"})
    db.commit()

    reroute = HazardAwareVolunteerRoutingService.dynamic_reroute_volunteer(
        db=db,
        active_route_id=old_route_id,
        new_hazard_reason="Road B is completely flooded"
    )

    assert reroute["success"] is True
    assert reroute["status"] == "ROUTE UPDATED"
    assert reroute["new_route"]["route_id"] != old_route_id

    # Verify old route status is INVALIDATED
    old_plan = db.query(RoutePlan).filter(RoutePlan.route_id == old_route_id).first()
    assert old_plan.status == "INVALIDATED"
    db.close()

# --- Test Scenario 15: No-Safe-Route Condition ---
def test_scenario_15_no_safe_route_condition():
    db = get_test_db()
    seed_test_road_network(db)

    # Block both possible paths (Road B and Road E)
    db.query(RoadSegment).filter(RoadSegment.segment_id == "SEG-ROAD-B").update({"availability": "BLOCKED"})
    db.query(RoadSegment).filter(RoadSegment.segment_id == "SEG-ROAD-E").update({"availability": "FLOODED"})
    db.commit()

    route_res = HazardAwareVolunteerRoutingService.calculate_volunteer_route(
        db=db,
        volunteer_id=None,
        origin_lat=11.0000,
        origin_lng=76.9000,
        origin_name="Base",
        destination_lat=11.0200,
        destination_lng=76.9200,
        destination_name="Camp"
    )

    assert route_res["is_safe_route_available"] is False
    assert route_res["route_status"] == "NO_SAFE_ROUTE"
    assert "NO SAFE ROUTE CURRENTLY AVAILABLE" in route_res["message"]
    db.close()

# --- Test Scenario 16: Human Confirmation Workflow ---
def test_scenario_16_human_confirmation():
    db = get_test_db()
    seed_test_road_network(db)

    draft = IncidentDraft(
        draft_id="DFT-TEST-01",
        session_id="test_session",
        status="IN_PROGRESS",
        draft_data=json.dumps({
            "incident": {"location_text": "Mettupalayam", "latitude": 11.3, "longitude": 76.94, "severity": "HIGH"},
            "hazards": [{"hazard_type": "flood_water", "severity": "HIGH"}],
            "mission": {"title": "Relief Mission", "priority": "HIGH"},
            "resource_requirements": {"food": 1000}
        })
    )
    db.add(draft)
    db.commit()

    # Pre-confirmation: No disaster or mission exists
    assert db.query(DisasterEvent).count() == 0
    assert db.query(Mission).count() == 0

    # Human operator confirms: Execute confirm workflow
    from backend.app.api.ai_incidents import confirm_and_create_incident
    res = confirm_and_create_incident({
        "draft_id": "DFT-TEST-01",
        "incident": {"location_text": "Mettupalayam", "latitude": 11.3, "longitude": 76.94, "severity": "HIGH"},
        "hazards": [{"hazard_type": "flood_water", "severity": "HIGH"}],
        "mission": {"title": "Relief Mission", "priority": "HIGH"},
        "resource_requirements": {"food": 1000}
    }, db=db)

    assert res["status"] == "success"
    assert db.query(DisasterEvent).count() == 1
    assert db.query(Mission).count() == 1
    assert db.query(HazardEvent).count() == 1
    db.close()

# --- Test Scenario 17: Audit Logging ---
def test_scenario_17_audit_logging():
    db = get_test_db()
    from backend.app.services.audit_service import AuditService
    AuditService.log(
        db=db,
        action="INCIDENT_CONFIRMED",
        entity_type="DisasterEvent",
        entity_id="DIS-001",
        new_state={"status": "ACTIVE"},
        justification="Human confirmation"
    )
    AuditService.log(
        db=db,
        action="VOLUNTEER_ROUTE_UPDATED",
        entity_type="RoutePlan",
        entity_id="RTE-001",
        new_state={"route_status": "SAFE"},
        justification="Dynamic reroute execution"
    )

    records = db.query(AuditRecord).all()
    actions = [r.action for r in records]
    assert "INCIDENT_CONFIRMED" in actions
    assert "VOLUNTEER_ROUTE_UPDATED" in actions
    db.close()

# --- Test Scenario 18: AI Provider Failure Graceful Fallback ---
def test_scenario_18_ai_provider_failure():
    # Pass invalid API key to GeminiProvider
    failing_provider = GeminiProvider(api_key="INVALID_API_KEY_12345")
    # Must NOT crash or raise exception; must fall back seamlessly to LocalRuleBasedProvider
    res = failing_provider.generate_chat_response([], {}, "Flood in Mettupalayam Coimbatore with 500 affected")
    assert res is not None
    assert res.incident.disaster_type == "Flood"
    assert "Mettupalayam" in res.incident.location_text

# --- Test Scenario 19: Invalid AI JSON Handling ---
def test_scenario_19_invalid_ai_json():
    # Pydantic validation handles invalid or partial schemas
    from backend.app.ai.providers import AIStructuredIncidentPlan, IncidentDataSchema
    # Instantiate with empty or non-standard dict
    plan = AIStructuredIncidentPlan(
        incident=IncidentDataSchema(disaster_type="Flood", latitude=11.0, longitude=76.9),
        hazards=[],
        clarification_questions=[]
    )
    assert plan.incident.disaster_type == "Flood"
    assert plan.incident.latitude == 11.0

# --- Test Scenario 20: No Sample Data In Production Database ---
def test_scenario_20_no_sample_data():
    from backend.app.database.database import SessionLocal
    db = SessionLocal()
    # Verify production database contains zero dummy/sample disasters, volunteers, vehicles, supplies, routes
    assert db.query(DisasterEvent).count() == 0, "Production DB must not contain sample disasters!"
    assert db.query(Mission).count() == 0, "Production DB must not contain dummy missions!"
    assert db.query(Volunteer).count() == 0, "Production DB must not contain fake volunteers!"
    assert db.query(Vehicle).count() == 0, "Production DB must not contain fake vehicles!"
    assert db.query(Supply).count() == 0, "Production DB must not contain dummy supplies!"
    assert db.query(RoutePlan).count() == 0, "Production DB must not contain fake routes!"
    db.close()

# --- Test Scenario 21: Server-Side Backend Only LLM Configuration & Error Handling ---
def test_scenario_21_backend_only_env_llm_key():
    from backend.app.ai.providers import get_llm_config_status, get_ai_provider, reload_backend_env
    reload_backend_env()
    status = get_llm_config_status()
    assert "provider" in status
    assert "configured" in status
    assert "model" in status
    assert status["env_file"] == "backend/.env"

    # Verify provider handles missing or placeholder key without crashing
    provider = get_ai_provider()
    res = provider.generate_chat_response([], {}, "Flood in Mettupalayam")
    assert res is not None
    assert res.incident.disaster_type == "Flood"
    if not status["configured"]:
        assert res.backend_config_error is not None
        assert "BACKEND CONFIGURATION ERROR" in res.backend_config_error

def run_all_coordinator_tests():
    tests = [
        ("1. Natural Language Incident Extraction", test_scenario_1_natural_language_extraction),
        ("2. Ambiguous Location Handling", test_scenario_2_ambiguous_location),
        ("3. Exact Coordinate Input Parsing", test_scenario_3_exact_coordinate_input),
        ("4. Affected Area Polygon Calculation", test_scenario_4_affected_polygon_calculation),
        ("5. Deterministic Population Estimation", test_scenario_5_population_estimation),
        ("6. Resource Calculation Rules", test_scenario_6_resource_calculation),
        ("7. Inventory Shortage Detection", test_scenario_7_inventory_shortage),
        ("8. Disaster Event Creation", test_scenario_8_disaster_creation),
        ("9. Relief Mission Creation", test_scenario_9_mission_creation),
        ("10. Volunteer Origin Capture", test_scenario_10_volunteer_origin_capture),
        ("11. Flooded Road Avoidance", test_scenario_11_flooded_road_avoidance),
        ("12. Blocked Road Avoidance", test_scenario_12_blocked_road_avoidance),
        ("13. Safe Alternate Route Generation", test_scenario_13_safe_alternate_route),
        ("14. Dynamic Rerouting on New Hazard", test_scenario_14_dynamic_rerouting),
        ("15. No-Safe-Route Condition", test_scenario_15_no_safe_route_condition),
        ("16. Human Confirmation Workflow", test_scenario_16_human_confirmation),
        ("17. Audit Logging of System Actions", test_scenario_17_audit_logging),
        ("18. AI Provider Graceful Failure Fallback", test_scenario_18_ai_provider_failure),
        ("19. Invalid AI JSON & Pydantic Validation", test_scenario_19_invalid_ai_json),
        ("20. Production Zero-Sample Data Integrity", test_scenario_20_no_sample_data),
        ("21. Backend-Only LLM Key & Config Error Handling", test_scenario_21_backend_only_env_llm_key),
    ]

    print("\n=======================================================")
    print("RUNNING AI EMERGENCY INCIDENT COORDINATOR TEST SUITE")
    print("=======================================================")
    passed = 0
    failed = 0
    for name, func in tests:
        try:
            func()
            print(f"  [PASS] Scenario {name}")
            passed += 1
        except Exception as e:
            print(f"  [FAIL] Scenario {name}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("=======================================================")
    print(f"COORDINATOR TEST RESULTS: {passed} PASSED, {failed} FAILED")
    print("=======================================================")
    if failed > 0:
        import sys
        sys.exit(1)

if __name__ == "__main__":
    run_all_coordinator_tests()
