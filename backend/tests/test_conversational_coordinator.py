import os
import json
import tempfile

os.environ.setdefault(
    "DISASTER_TEST_DB",
    f"sqlite:///{os.path.join(tempfile.gettempdir(), 'disaster_relief_unit_tests.db')}"
)

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database.database import get_db, SessionLocal
from backend.app.models.models import IncidentDraft, AuditRecord, DisasterEvent, Mission, RoutePlan

client = TestClient(app)

def test_initial_question_clean():
    """Verify Section 1 & 3: Chatbot always starts with district question and has zero demo data."""
    session_id = "test_clean_session_1"
    res = client.post("/api/ai/incidents/new", json={"session_id": session_id})
    assert res.status_code == 200
    data = res.json()
    assert data["current_step"] == "district"
    assert len(data["conversation_history"]) == 1
    assert data["conversation_history"][0]["role"] == "assistant"
    assert data["conversation_history"][0]["content"] == "Which district did the disaster happen in?"
    assert "Mettupalayam" not in json.dumps(data)
    assert "Anna Nagar" not in json.dumps(data)

def test_refresh_persistence():
    """Verify Section 24: Page refresh restores active conversation, current step, and answers."""
    session_id = "test_persistence_session"
    # Start fresh
    client.post("/api/ai/incidents/new", json={"session_id": session_id})

    # Answer Question 1: District
    r1 = client.post("/api/ai/incidents/chat", json={
        "session_id": session_id,
        "message": "Coimbatore"
    })
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["current_step"] == "town"
    assert "Which town, city, or area is affected?" in d1["bot_reply"]

    # Answer Question 2: Town
    r2 = client.post("/api/ai/incidents/chat", json={
        "session_id": session_id,
        "message": "Mettupalayam"
    })
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["current_step"] == "disaster_type"
    assert "What type of disaster happened?" in d2["bot_reply"]
    assert len(d2["options"]) > 0

    # SIMULATE PAGE REFRESH: GET /api/ai/incidents/active
    r_refresh = client.get(f"/api/ai/incidents/active?session_id={session_id}")
    assert r_refresh.status_code == 200
    d_refresh = r_refresh.json()

    # Verify conversation state was restored exactly
    assert d_refresh["current_step"] == "disaster_type"
    assert len(d_refresh["conversation_history"]) == 5  # Initial Q + User A1 + Bot Q2 + User A2 + Bot Q3
    assert d_refresh["draft_data"]["answers"]["district"] == "Coimbatore"
    assert d_refresh["draft_data"]["answers"]["town"] == "Mettupalayam"
    assert len(d_refresh["options"]) > 0

def test_full_section_36_conversational_flow():
    """Verify Section 36: Full end-to-end conversation flow for Flood disaster."""
    session_id = "test_flood_full_flow"
    client.post("/api/ai/incidents/new", json={"session_id": session_id})

    # Step 1: District
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Coimbatore"})
    assert "town" in r.json()["bot_reply"].lower()

    # Step 2: Town
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Mettupalayam"})
    assert "disaster" in r.json()["bot_reply"].lower()

    # Step 3: Disaster Type
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Flood"})
    assert "severe" in r.json()["bot_reply"].lower()

    # Step 4: Severity
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "High"})
    assert "area" in r.json()["bot_reply"].lower()

    # Step 5: Affected Area
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "2 km radius"})
    assert "how many people are affected" in r.json()["bot_reply"].lower()

    # Step 6: Affected Population
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "3000"})
    assert "stranded" in r.json()["bot_reply"].lower() or "evacuation" in r.json()["bot_reply"].lower()

    # Step 7: Stranded Population
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "500"})
    assert "road" in r.json()["bot_reply"].lower()

    # Step 8: Road hazards
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Yes, two roads are flooded."})
    assert "medical" in r.json()["bot_reply"].lower()

    # Step 9: Medical assistance
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Yes, some people need medical help."})
    assert "evacuation" in r.json()["bot_reply"].lower()

    # Step 10: Evacuation
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Yes"})
    assert "support" in r.json()["bot_reply"].lower() or "assistance" in r.json()["bot_reply"].lower()

    # Step 11: Immediate assistance
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Food, drinking water, boats"})
    assert "start from" in r.json()["bot_reply"].lower()

    # Step 12: Volunteer origin
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Gandhipuram"})
    d_final = r.json()
    assert d_final["is_complete"] is True
    assert d_final["ready_for_preview"] is True

    # Check calculated draft data
    incident = d_final["draft_data"]["incident"]
    assert incident["district"] == "Coimbatore"
    assert incident["town"] == "Mettupalayam"
    assert incident["latitude"] is not None
    assert incident["longitude"] is not None
    assert incident["affected_area_km2"] > 0
    assert incident["reported_population"] == 3000
    assert incident["stranded_population"] == 500
    assert incident["evacuation_required"] is True

    # Check resource requirements
    reqs = d_final["draft_data"]["resource_requirements"]
    assert reqs["vehicles"] > 0
    assert reqs["volunteers"] > 0
    assert reqs["food"] > 0
    assert reqs["water"] > 0
    assert reqs["medical_kits"] > 0

    # Human Confirmation
    conf = client.post("/api/ai/incidents/confirm", json={
        "draft_id": d_final["draft_id"],
        "incident": incident,
        "hazards": d_final["draft_data"]["hazards"],
        "mission": d_final["draft_data"]["mission"],
        "resource_requirements": reqs
    })
    assert conf.status_code == 200
    conf_data = conf.json()
    assert conf_data["status"] == "success"
    assert conf_data["disaster_id"].startswith("DIS-")
    assert conf_data["mission_id"].startswith("MSN-")
    assert conf_data["route_id"] is not None

def test_earthquake_question_flow():
    """Verify Section 6: Earthquake dynamic flow asks for building collapse, trapped people, injured."""
    session_id = "test_eq_flow"
    client.post("/api/ai/incidents/new", json={"session_id": session_id})

    client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Salem"})
    client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Attur"})
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Earthquake"})
    assert "severity" in r.json()["bot_reply"].lower() or "impact" in r.json()["bot_reply"].lower()

    client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Critical"})
    client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "5 km radius"})
    client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "5000"})
    r = client.post("/api/ai/incidents/chat", json={"session_id": session_id, "message": "Yes, buildings collapsed"})
    # Next should ask about trapped people
    assert "trapped" in r.json()["bot_reply"].lower() or "building" in r.json()["bot_reply"].lower() or "injured" in r.json()["bot_reply"].lower()

def test_audit_logs_recorded():
    """Verify Section 34: Audit logs exist for AI intake actions."""
    db = SessionLocal()
    try:
        actions = [r.action for r in db.query(AuditRecord).all()]
        assert "AI_DRAFT_CREATED" in actions
        assert "LOCATION_RESOLVED" in actions
        assert "DISASTER_IDENTIFIED" in actions
        assert "RESOURCE_PLAN_CREATED" in actions
    finally:
        db.close()
