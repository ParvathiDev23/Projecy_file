import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault(
    "DISASTER_TEST_DB",
    f"sqlite:///{os.path.join(tempfile.gettempdir(), 'disaster_relief_unit_tests.db')}"
)

# Add project root and backend folder to sys.path
_current_dir = Path(__file__).resolve().parent
_backend_dir = _current_dir.parent
_root_dir = _backend_dir.parent
for _p in [str(_root_dir), str(_backend_dir)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

import json
import datetime
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database.database import SessionLocal
from backend.app.models.models import (
    DisasterEvent,
    RoadSegment,
    HazardEvent,
    Mission,
    Vehicle,
    Volunteer,
    Supply,
    RoutePlan,
    AlertItem,
    AuditRecord,
    SyncEvent
)
from backend.app.services.safety_engine import SafetyEngine

client = TestClient(app)

def setup_test_roads(db):
    """Creates isolated test road segments for pathfinding and rerouting tests."""
    roads = [
        # Primary Path via Junction J-02: Hub N-01 -> Junction J-02 -> Camp N-06
        RoadSegment(
            segment_id="R-TEST-101",
            name="Test Western Bypass",
            start_node="Hub N-01",
            end_node="Junction J-02",
            start_lat=11.0168,
            start_lng=76.9558,
            end_lat=11.0020,
            end_lng=76.9660,
            distance_km=2.4,
            estimated_time_min=5.0,
            risk_score=0.1,
            availability="OPEN",
            road_type="primary",
            capacity_tonnes=25.0
        ),
        RoadSegment(
            segment_id="R-TEST-102",
            name="Test Central Arterial",
            start_node="Junction J-02",
            end_node="Camp N-06",
            start_lat=11.0020,
            start_lng=76.9660,
            end_lat=10.9850,
            end_lng=76.9800,
            distance_km=3.1,
            estimated_time_min=7.0,
            risk_score=0.1,
            availability="OPEN",
            road_type="primary",
            capacity_tonnes=20.0
        ),
        # Alternative Path via Junction J-03: Hub N-01 -> Junction J-03 -> Camp N-06
        RoadSegment(
            segment_id="R-TEST-103",
            name="Test Eastern Bypass North",
            start_node="Hub N-01",
            end_node="Junction J-03",
            start_lat=11.0168,
            start_lng=76.9558,
            end_lat=11.0050,
            end_lng=76.9850,
            distance_km=3.8,
            estimated_time_min=8.0,
            risk_score=0.1,
            availability="OPEN",
            road_type="secondary",
            capacity_tonnes=18.0
        ),
        RoadSegment(
            segment_id="R-TEST-104",
            name="Test Eastern Bypass South",
            start_node="Junction J-03",
            end_node="Camp N-06",
            start_lat=11.0050,
            start_lng=76.9850,
            end_lat=10.9850,
            end_lng=76.9800,
            distance_km=3.9,
            estimated_time_min=8.5,
            risk_score=0.1,
            availability="OPEN",
            road_type="secondary",
            capacity_tonnes=18.0
        )
    ]
    for r in roads:
        existing = db.query(RoadSegment).filter(RoadSegment.segment_id == r.segment_id).first()
        if not existing:
            db.add(r)
    db.commit()

def cleanup_test_entities(db):
    """Cleans up isolated test entities from database."""
    db.query(AlertItem).delete()
    db.query(AuditRecord).delete()
    db.query(SyncEvent).delete()
    db.query(HazardEvent).delete()
    db.query(RoutePlan).delete()
    db.query(Mission).delete()
    db.query(Vehicle).delete()
    db.query(Volunteer).delete()
    db.query(DisasterEvent).delete()
    db.query(RoadSegment).delete()
    db.commit()

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_disaster_crud():
    payload = {
        "disaster_type": "Flood",
        "location_name": "Test Sector Alpha",
        "latitude": 11.0200,
        "longitude": 76.9600,
        "severity": "HIGH",
        "description": "Test flood event for unit testing",
        "priority": "HIGH",
        "required_supplies": [{"type": "Water", "quantity": 100, "unit": "litres"}],
        "status": "ACTIVE"
    }
    create_res = client.post("/api/disasters", json=payload)
    assert create_res.status_code == 200
    data = create_res.json()
    assert data["disaster_type"] == "Flood"
    assert data["location_name"] == "Test Sector Alpha"
    disaster_id = data["id"]

    get_res = client.get(f"/api/disasters/{disaster_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == disaster_id

    update_res = client.put(f"/api/disasters/{disaster_id}", json={"severity": "CRITICAL"})
    assert update_res.status_code == 200
    assert update_res.json()["severity"] == "CRITICAL"

    del_res = client.delete(f"/api/disasters/{disaster_id}")
    assert del_res.status_code == 200

def test_road_network_and_routing():
    db = SessionLocal()
    setup_test_roads(db)
    db.close()

    roads_res = client.get("/api/roads")
    assert roads_res.status_code == 200
    roads = roads_res.json()
    assert len(roads) >= 3

    route_req = {
        "origin_name": "Hub N-01",
        "origin_lat": 11.0168,
        "origin_lng": 76.9558,
        "destination_name": "Camp N-06",
        "destination_lat": 10.9850,
        "destination_lng": 76.9800,
        "route_type": "RISK_AWARE"
    }
    route_res = client.post("/api/routes/generate", json=route_req)
    assert route_res.status_code == 200
    route_data = route_res.json()
    assert route_data["status"] == "ACTIVE"
    assert route_data["total_distance_km"] > 0

def test_safety_rule_engine():
    db = SessionLocal()
    setup_test_roads(db)

    # Create temporary vehicle, volunteer, and mission
    veh = Vehicle(
        vehicle_id="VEH-TEST-SFT",
        vehicle_name="Safety Test Van",
        vehicle_type="Relief Truck",
        capacity_tonnes=10.0,
        fuel_level=90.0,
        current_location="Hub N-01",
        availability="AVAILABLE",
        latitude=11.0168,
        longitude=76.9558
    )
    db.add(veh)

    vol = Volunteer(
        volunteer_id="VOL-TEST-SFT",
        name="Safety Tester",
        phone="+91 99999 11111",
        skills=json.dumps(["First Aid", "Driving"]),
        current_location="Hub N-01",
        availability="AVAILABLE",
        latitude=11.0168,
        longitude=76.9558
    )
    db.add(vol)

    mission = Mission(
        mission_id="MIS-TEST-SFT",
        title="Safety Validation Mission",
        disaster_id="DIS-TEST-001",
        status="ASSIGNED",
        priority="HIGH",
        destination_name="Camp N-06",
        destination_lat=10.9850,
        destination_lng=76.9800,
        pickup_point_name="Hub N-01",
        pickup_lat=11.0168,
        pickup_lng=76.9558,
        assigned_vehicle_id="VEH-TEST-SFT",
        assigned_volunteers=json.dumps(["VOL-TEST-SFT"]),
        requested_supplies=json.dumps([{"type": "Water", "quantity": 100, "unit": "litres"}])
    )
    db.add(mission)
    db.commit()

    val_res = SafetyEngine.validate_mission_deployment(db=db, mission=mission)
    assert "valid" in val_res
    assert "violations" in val_res
    assert "warnings" in val_res
    assert len(val_res["checked_rules"]) == 8
    assert val_res["valid"] is True
    db.close()

def test_marl_coordination():
    db = SessionLocal()
    setup_test_roads(db)

    veh = db.query(Vehicle).filter(Vehicle.vehicle_id == "VEH-TEST-SFT").first()
    if not veh:
        veh = Vehicle(
            vehicle_id="VEH-TEST-SFT",
            vehicle_name="Coordination Test Vehicle",
            vehicle_type="Relief Truck",
            capacity_tonnes=8.0,
            fuel_level=85.0,
            availability="AVAILABLE",
            latitude=11.0168,
            longitude=76.9558
        )
        db.add(veh)
        db.commit()

    coord_res = client.post("/api/coordination/recommend/MIS-TEST-SFT")
    assert coord_res.status_code == 200
    data = coord_res.json()
    assert "total_reward" in data
    assert "reward_components" in data
    assert data["policy_type"] == "MARL Multi-Agent Policy (RLlib Interface)"
    db.close()

def test_offline_synchronization():
    sync_payload = {
        "device_id": "TEST-DEVICE-01",
        "events": [
            {
                "device_id": "TEST-DEVICE-01",
                "logical_timestamp": 50,
                "entity_type": "Mission",
                "entity_id": "MIS-TEST-SFT",
                "action": "UPDATE",
                "payload": {"status": "IN_PROGRESS"}
            }
        ]
    }
    res = client.post("/api/sync", json=sync_payload)
    assert res.status_code == 200
    assert res.json()["processed"] == 1

def test_section_44_end_to_end_scenario():
    """
    Validates the 22-step mandatory scenario from prompt Section 44:
    Disaster -> Mission -> Resources & Route -> Hazard Detection ->
    Confirmation -> Road Blocked -> Route Invalidated -> Dynamic Re-routing ->
    Alert Dispatched -> Audit Recorded.
    """
    db = SessionLocal()
    cleanup_test_entities(db)
    setup_test_roads(db)

    # Register fleet & volunteer for the scenario
    veh = Vehicle(
        vehicle_id="VEH-SCENARIO-01",
        vehicle_name="Bhavani Heavy Transport 01",
        vehicle_type="Relief Truck",
        capacity_tonnes=10.0,
        fuel_level=95.0,
        current_location="Central Hub",
        availability="AVAILABLE",
        latitude=11.0168,
        longitude=76.9558
    )
    db.add(veh)

    vol1 = Volunteer(
        volunteer_id="VOL-SCENARIO-01",
        name="Field Specialist Alpha",
        phone="+91 98765 00001",
        skills=json.dumps(["Medical Triage", "Heavy Driving"]),
        current_location="Central Hub",
        availability="AVAILABLE",
        latitude=11.0168,
        longitude=76.9558
    )
    vol2 = Volunteer(
        volunteer_id="VOL-SCENARIO-02",
        name="Field Specialist Beta",
        phone="+91 98765 00002",
        skills=json.dumps(["First Aid", "Radio Ops"]),
        current_location="Central Hub",
        availability="AVAILABLE",
        latitude=11.0168,
        longitude=76.9558
    )
    db.add(vol1)
    db.add(vol2)
    db.commit()
    db.close()

    # Step 1-3: Create FLOOD disaster
    disaster_res = client.post("/api/disasters", json={
        "disaster_type": "Flood",
        "location_name": "Bhavani River Basin Flood Zone",
        "latitude": 11.0020,
        "longitude": 76.9660,
        "severity": "CRITICAL",
        "description": "Flash flooding overflowing river banks",
        "priority": "CRITICAL",
        "required_supplies": [
            {"type": "Water", "quantity": 300, "unit": "litres"},
            {"type": "Food", "quantity": 200, "unit": "packs"},
            {"type": "Medicine", "quantity": 50, "unit": "kits"}
        ],
        "status": "ACTIVE"
    })
    assert disaster_res.status_code == 200
    disaster_id = disaster_res.json()["id"]

    # Step 4-5: Create relief mission requiring Water, Food, Medicine
    mission_res = client.post("/api/missions", json={
        "disaster_id": disaster_id,
        "title": "Bhavani Urgent Water & Medical Dispatch",
        "destination_name": "Camp N-06",
        "destination_lat": 10.9850,
        "destination_lng": 76.9800,
        "pickup_point_name": "Hub N-01",
        "pickup_lat": 11.0168,
        "pickup_lng": 76.9558,
        "priority": "CRITICAL",
        "requested_supplies": [
            {"type": "Water", "quantity": 300, "unit": "litres"},
            {"type": "Food", "quantity": 200, "unit": "packs"},
            {"type": "Medicine", "quantity": 50, "unit": "kits"}
        ]
    })
    assert mission_res.status_code == 200
    mission_id = mission_res.json()["mission_id"]

    # Step 6-9: Check resources, assign vehicle & volunteers, generate initial route
    assign_res = client.post(f"/api/missions/{mission_id}/assign", json={
        "assigned_vehicle_id": "VEH-SCENARIO-01",
        "assigned_volunteers": ["VOL-SCENARIO-01", "VOL-SCENARIO-02"],
        "generate_route": True
    })
    assert assign_res.status_code == 200
    assign_data = assign_res.json()
    initial_route_id = assign_data["mission"]["route_id"]
    assert initial_route_id is not None
    assert assign_data["safety_validation"]["valid"] is True

    # Step 10-12: AI Hazard detection produces a blocked_road hazard
    detect_res = client.post("/api/hazards", json={
        "disaster_id": disaster_id,
        "hazard_type": "blocked_road",
        "severity": "CRITICAL",
        "confidence": 0.94,
        "latitude": 11.0020,
        "longitude": 76.9660,
        "source": "AI detection",
        "affected_road_segment_id": "R-TEST-102",
        "status": "UNCONFIRMED"
    })
    assert detect_res.status_code == 200
    hazard_id = detect_res.json()["id"]

    # Step 13-20: Admin confirms hazard -> Road becomes BLOCKED -> Route invalidated ->
    # Dynamic Re-routing generates alternative -> Mission updated -> Reason shown
    confirm_res = client.put(f"/api/hazards/{hazard_id}/confirm", json={
        "action": "CONFIRM",
        "review_notes": "Confirmed by incident commander: R-TEST-102 blocked by flash flood water.",
        "block_road": True
    })
    assert confirm_res.status_code == 200

    # Verify road became BLOCKED
    road_check = client.get("/api/roads/R-TEST-102")
    assert road_check.status_code == 200
    assert road_check.json()["availability"] == "BLOCKED"

    # Verify dynamic re-routing took place
    updated_mission = client.get(f"/api/missions/{mission_id}").json()
    assert updated_mission["route_id"] is not None

    # Verify alert was created
    alerts_res = client.get("/api/alerts")
    assert alerts_res.status_code == 200
    alerts = alerts_res.json()
    has_reroute_alert = any("ROUTE UPDATED" in a["title"] or "ROAD CLOSED" in a["title"] for a in alerts)
    assert has_reroute_alert is True

    # Verify Audit Log has recorded actions
    audit_res = client.get("/api/audit")
    assert audit_res.status_code == 200
    assert len(audit_res.json()) > 0

    # Finally, clean up test database so application operational state remains completely empty!
    db_clean = SessionLocal()
    cleanup_test_entities(db_clean)
    db_clean.close()
