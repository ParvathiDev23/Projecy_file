import os
import sys
import uuid
import json
import math
import logging
import datetime
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.models.models import (
    IncidentDraft, DisasterEvent, HazardEvent, Mission, RoutePlan,
    Vehicle, Volunteer, Supply, AlertItem, AuditRecord, RoadSegment, RegionState
)
from backend.app.ai.providers import get_ai_provider, AIStructuredIncidentPlan, get_llm_config_status, classify_llm_error
from backend.app.services.geocoding_service import GeocodingService
from backend.app.services.population_engine import PopulationEstimationEngine
from backend.app.services.resource_engine import ResourcePlanningEngine
from backend.app.services.volunteer_routing import HazardAwareVolunteerRoutingService
from backend.app.services.safety_engine import SafetyEngine
from backend.app.services.ws_manager import manager

from backend.app.services.question_engine import DisasterQuestionEngine, DISASTER_OPTIONS

router = APIRouter(prefix="/api/ai/incidents", tags=["AI Emergency Incident Coordinator"])

@router.get("/config-status")
def get_coordinator_config_status():
    """Returns status of server-side LLM configuration without exposing secret keys."""
    return get_llm_config_status()

@router.get("/active")
def get_active_incident_draft(
    session_id: str = Query("operator_session"),
    db: Session = Depends(get_db)
):
    draft = db.query(IncidentDraft).filter(
        IncidentDraft.session_id == session_id,
        IncidentDraft.status == "IN_PROGRESS"
    ).order_by(IncidentDraft.created_at.desc()).first()

    if not draft:
        draft_id = f"DFT-{uuid.uuid4().hex[:8].upper()}"
        initial_q = DisasterQuestionEngine.get_initial_question()
        init_history = [{
            "role": "assistant",
            "content": initial_q["question"],
            "timestamp": datetime.datetime.utcnow().strftime("%I:%M %p")
        }]
        init_draft_data = {
            "answers": {},
            "current_step": initial_q["step_id"],
            "options": initial_q["options"],
            "incident": {},
            "hazards": [],
            "mission": {},
            "resource_requirements": {},
            "inventory_comparison": {},
            "is_complete": False,
            "progress": DisasterQuestionEngine.compute_progress({})
        }
        draft = IncidentDraft(
            draft_id=draft_id,
            session_id=session_id,
            status="IN_PROGRESS",
            conversation_history=json.dumps(init_history),
            draft_data=json.dumps(init_draft_data)
        )
        db.add(draft)
        db.commit()
        db.refresh(draft)

    conv_history = json.loads(draft.conversation_history or "[]")
    draft_data = json.loads(draft.draft_data or "{}")
    answers = draft_data.get("answers", {})
    current_step = draft_data.get("current_step")

    if not current_step:
        next_step, next_q, options, is_complete = DisasterQuestionEngine.determine_next_question(answers)
        current_step = next_step
        draft_data["current_step"] = current_step
        draft_data["options"] = options
        draft_data["is_complete"] = is_complete

    progress = DisasterQuestionEngine.compute_progress(answers)
    draft_data["progress"] = progress

    cfg_status = get_llm_config_status()
    opt_list = draft_data.get("options", [])
    step_cur = draft_data.get("current_step", "district")
    opt_lower = [str(o).lower().strip() for o in opt_list]
    is_multi = (step_cur in ["immediate_assistance", "emergency_support"]) or (
        sum(1 for k in ["food", "drinking water", "water", "shelter", "medical", "evacuation"] if k in opt_lower) >= 2
    )
    return {
        "draft_id": draft.draft_id,
        "session_id": draft.session_id,
        "status": draft.status,
        "conversation_history": conv_history,
        "draft_data": draft_data,
        "current_step": step_cur,
        "options": opt_list,
        "multi_select": is_multi,
        "progress": progress,
        "is_complete": draft_data.get("is_complete", False),
        "ready_for_preview": bool(draft_data.get("incident", {}).get("latitude") and draft_data.get("incident", {}).get("affected_area_km2")) or draft_data.get("is_complete", False),
        "backend_config_error": cfg_status["error"] if not cfg_status["configured"] else None,
        "llm_config": cfg_status
    }

@router.post("/new")
def start_new_incident_draft(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    session_id = payload.get("session_id", "operator_session")

    existing = db.query(IncidentDraft).filter(
        IncidentDraft.session_id == session_id,
        IncidentDraft.status == "IN_PROGRESS"
    ).all()
    for ex in existing:
        ex.status = "ARCHIVED"
        ex.updated_at = datetime.datetime.utcnow()

    draft_id = f"DFT-{uuid.uuid4().hex[:8].upper()}"
    initial_q = DisasterQuestionEngine.get_initial_question()
    init_history = [{
        "role": "assistant",
        "content": initial_q["question"],
        "timestamp": datetime.datetime.utcnow().strftime("%I:%M %p")
    }]
    init_draft_data = {
        "answers": {},
        "current_step": initial_q["step_id"],
        "options": initial_q["options"],
        "incident": {},
        "hazards": [],
        "mission": {},
        "resource_requirements": {},
        "inventory_comparison": {},
        "is_complete": False,
        "progress": DisasterQuestionEngine.compute_progress({})
    }
    draft = IncidentDraft(
        draft_id=draft_id,
        session_id=session_id,
        status="IN_PROGRESS",
        conversation_history=json.dumps(init_history),
        draft_data=json.dumps(init_draft_data)
    )
    db.add(draft)

    db.add(AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Operator",
        action="AI_DRAFT_CREATED",
        entity_type="IncidentDraft",
        entity_id=draft_id,
        old_state="{}",
        new_state=json.dumps({"session_id": session_id}),
        justification="Clean incident coordinator draft initiated"
    ))
    db.commit()
    db.refresh(draft)

    cfg_status = get_llm_config_status()
    return {
        "draft_id": draft.draft_id,
        "session_id": draft.session_id,
        "status": draft.status,
        "conversation_history": init_history,
        "draft_data": init_draft_data,
        "current_step": initial_q["step_id"],
        "options": initial_q["options"],
        "multi_select": False,
        "progress": DisasterQuestionEngine.compute_progress({}),
        "is_complete": False,
        "ready_for_preview": False,
        "backend_config_error": cfg_status["error"] if not cfg_status["configured"] else None,
        "llm_config": cfg_status
    }

@router.post("/chat")
def incident_coordinator_chat(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    session_id = payload.get("session_id", "operator_session")
    message = payload.get("message", "").strip()
    draft_id = payload.get("draft_id")
    emergency_support_payload = payload.get("emergency_support")

    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    draft = None
    if draft_id:
        draft = db.query(IncidentDraft).filter(IncidentDraft.draft_id == draft_id).first()

    if not draft:
        draft = db.query(IncidentDraft).filter(
            IncidentDraft.session_id == session_id,
            IncidentDraft.status == "IN_PROGRESS"
        ).order_by(IncidentDraft.created_at.desc()).first()

    if not draft:
        draft_id = f"DFT-{uuid.uuid4().hex[:8].upper()}"
        initial_q = DisasterQuestionEngine.get_initial_question()
        draft = IncidentDraft(
            draft_id=draft_id,
            session_id=session_id,
            status="IN_PROGRESS",
            conversation_history=json.dumps([{
                "role": "assistant",
                "content": initial_q["question"],
                "timestamp": datetime.datetime.utcnow().strftime("%I:%M %p")
            }]),
            draft_data=json.dumps({
                "answers": {},
                "current_step": initial_q["step_id"],
                "options": initial_q["options"]
            })
        )
        db.add(draft)
        db.commit()
        db.refresh(draft)

    try:
        conv_history = json.loads(draft.conversation_history) if draft.conversation_history else []
    except Exception:
        conv_history = []

    try:
        current_data = json.loads(draft.draft_data) if draft.draft_data else {}
    except Exception:
        current_data = {}

    answers = current_data.get("answers", {})
    current_step = current_data.get("current_step", "district")

    # 1. Parse user input using DisasterQuestionEngine
    updated_answers = DisasterQuestionEngine.extract_answers_from_text(current_step, message, answers)
    if emergency_support_payload and isinstance(emergency_support_payload, list):
        updated_answers["emergency_support"] = emergency_support_payload
        updated_answers["immediate_assistance"] = message

    # 1b. Server-Side AI Intelligence: Invoke LLM when freeform narrative or unresolved step requires extraction
    llm_error = None
    step_resolved = bool(updated_answers.get(current_step)) or (updated_answers != answers)
    needs_llm = (not step_resolved) or len(message.split()) > 6
    if needs_llm:
        provider = get_ai_provider()
        try:
            ai_res = provider.generate_chat_response(conv_history, current_data, message)
            if ai_res:
                if ai_res.backend_config_error:
                    llm_error = ai_res.backend_config_error
                if ai_res.incident:
                    inc = ai_res.incident
                    if not updated_answers.get("disaster_type") and inc.disaster_type and current_step == "disaster_type":
                        updated_answers["disaster_type"] = inc.disaster_type
                    if not updated_answers.get("severity") and inc.severity and current_step == "severity":
                        updated_answers["severity"] = inc.severity
                    if not updated_answers.get("reported_population") and inc.reported_population and current_step in ["affected_population", "impact"]:
                        updated_answers["reported_population"] = inc.reported_population
                    if not updated_answers.get("stranded_population") and inc.stranded_population and current_step in ["stranded_population", "impact"]:
                        updated_answers["stranded_population"] = inc.stranded_population
                    if not updated_answers.get("injured_population") and inc.injured_population:
                        updated_answers["injured_population"] = inc.injured_population
                    if inc.evacuation_required is not None and "evacuation_required" not in updated_answers and current_step == "evacuation_required":
                        updated_answers["evacuation_required"] = inc.evacuation_required
        except Exception as e:
            classified = classify_llm_error(e, os.getenv("LLM_PROVIDER", "gemini"), os.getenv("LLM_MODEL", "gemini-3.8-flash"))
            logger.error(f"[AI INCIDENTS CHAT ERROR] {classified}")
            import sys
            sys.stderr.write(f"\n[AI INCIDENTS CHAT ERROR] {classified}\n")
            sys.stderr.flush()
            llm_error = classified

    # 2. Location geocoding if district or town are updated
    ambiguity_message = None
    district = updated_answers.get("district")
    town = updated_answers.get("town")
    if (district or town) and (not updated_answers.get("latitude") or not updated_answers.get("longitude")):
        loc_str = f"{town}, {district}" if town and district else (town or district)
        geo_res = GeocodingService.resolve_location(loc_str)
        if geo_res.get("latitude") and geo_res.get("longitude") and not geo_res.get("is_ambiguous"):
            updated_answers["latitude"] = geo_res["latitude"]
            updated_answers["longitude"] = geo_res["longitude"]
            updated_answers["address"] = geo_res.get("formatted_address") or loc_str
            db.add(AuditRecord(
                record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
                timestamp=datetime.datetime.utcnow(),
                actor="GeocodingService",
                action="LOCATION_RESOLVED",
                entity_type="IncidentDraft",
                entity_id=draft.draft_id,
                old_state="{}",
                new_state=json.dumps({"lat": geo_res["latitude"], "lng": geo_res["longitude"], "address": loc_str}),
                justification="Geocoded disaster location"
            ))
        elif geo_res.get("is_ambiguous"):
            ambiguity_message = geo_res.get("ambiguity_message")

    # 3. Affected Area calculation
    area_km2 = updated_answers.get("affected_area_km2")
    lat = updated_answers.get("latitude")
    lng = updated_answers.get("longitude")
    if lat and lng and area_km2 and not updated_answers.get("affected_polygon"):
        radius_m = (math.sqrt((area_km2 * 1_000_000) / math.pi))
        polygon = PopulationEstimationEngine.generate_circle_polygon(lat, lng, radius_m)
        updated_answers["affected_polygon"] = polygon
        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="PopulationEstimationEngine",
            action="AFFECTED_AREA_CREATED",
            entity_type="IncidentDraft",
            entity_id=draft.draft_id,
            old_state="{}",
            new_state=json.dumps({"area_km2": area_km2, "radius_m": radius_m}),
            justification="Constructed affected area spatial polygon"
        ))

    # 4. Population Estimation
    pop_est = None
    if area_km2:
        pop_est = PopulationEstimationEngine.estimate_population(
            area_km2=area_km2,
            disaster_type=updated_answers.get("disaster_type", "Flood"),
            severity=updated_answers.get("severity", "HIGH"),
            reported_population=updated_answers.get("reported_population") or updated_answers.get("affected_population")
        )
        updated_answers["estimated_population"] = pop_est["estimated_affected_population"]
        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="PopulationEstimationEngine",
            action="POPULATION_ESTIMATED",
            entity_type="IncidentDraft",
            entity_id=draft.draft_id,
            old_state="{}",
            new_state=json.dumps(pop_est),
            justification="Calculated geospatial population impact"
        ))

    # 5. Deterministic Resource Planning & Inventory Comparison
    effective_pop = updated_answers.get("reported_population") or updated_answers.get("affected_population") or updated_answers.get("estimated_population") or 100
    res_requirements = ResourcePlanningEngine.calculate_requirements(
        disaster_type=updated_answers.get("disaster_type", "Flood"),
        severity=updated_answers.get("severity", "HIGH"),
        affected_area_km2=area_km2 or 1.0,
        affected_population=effective_pop,
        stranded_population=updated_answers.get("stranded_population") or 0,
        injured_population=updated_answers.get("injured_population") or 0,
        evacuation_required=bool(updated_answers.get("evacuation_required"))
    )
    inv_comparison = ResourcePlanningEngine.compare_with_inventory(db, res_requirements)

    db.add(AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="ResourcePlanningEngine",
        action="RESOURCE_PLAN_CREATED",
        entity_type="IncidentDraft",
        entity_id=draft.draft_id,
        old_state="{}",
        new_state=json.dumps({"requirements": res_requirements, "shortage": inv_comparison["shortage_detected"]}),
        justification="Generated deterministic resource requirements from impact model"
    ))

    # 6. Hazards detection
    hazards_list = []
    road_haz = updated_answers.get("road_hazards")
    if road_haz and ("flood" in road_haz.lower() or "block" in road_haz.lower() or "debris" in road_haz.lower() or "yes" in road_haz.lower()):
        hazards_list.append({
            "hazard_type": "flooded_road" if "flood" in road_haz.lower() else "blocked_road",
            "severity": updated_answers.get("severity", "HIGH"),
            "confidence": 0.95,
            "latitude": lat or 11.0168,
            "longitude": lng or 76.9558,
            "source": "OPERATOR_REPORT",
            "description": f"Reported during incident intake: {road_haz}"
        })
    elif updated_answers.get("disaster_type") == "Earthquake" and updated_answers.get("building_damage"):
        hazards_list.append({
            "hazard_type": "collapsed_structure",
            "severity": "CRITICAL",
            "confidence": 0.9,
            "latitude": lat or 11.0168,
            "longitude": lng or 76.9558,
            "source": "OPERATOR_REPORT",
            "description": str(updated_answers.get("building_damage"))
        })

    # 7. Milestone Audit for Disaster Identification
    if updated_answers.get("disaster_type") and not answers.get("disaster_type"):
        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="DisasterQuestionEngine",
            action="DISASTER_IDENTIFIED",
            entity_type="IncidentDraft",
            entity_id=draft.draft_id,
            old_state="{}",
            new_state=json.dumps({"disaster_type": updated_answers.get("disaster_type"), "severity": updated_answers.get("severity")}),
            justification="Identified disaster type and initialized dynamic question engine"
        ))

    # 8. Determine next question
    next_step, next_question_text, options, is_complete = DisasterQuestionEngine.determine_next_question(updated_answers)
    opts_lower = [str(o).lower().strip() for o in (options or [])]
    is_multi = (next_step in ["immediate_assistance", "emergency_support"]) or (
        sum(1 for k in ["food", "drinking water", "water", "shelter", "medical", "evacuation"] if k in opts_lower) >= 2
    )

    bot_reply = ambiguity_message if ambiguity_message else next_question_text

    incident_dict = {
        "district": updated_answers.get("district", ""),
        "town": updated_answers.get("town", ""),
        "disaster_type": updated_answers.get("disaster_type", ""),
        "severity": updated_answers.get("severity", "HIGH"),
        "latitude": updated_answers.get("latitude"),
        "longitude": updated_answers.get("longitude"),
        "address": updated_answers.get("address", ""),
        "affected_area_km2": updated_answers.get("affected_area_km2"),
        "affected_polygon": updated_answers.get("affected_polygon"),
        "reported_population": updated_answers.get("reported_population") or updated_answers.get("affected_population"),
        "estimated_population": updated_answers.get("estimated_population"),
        "stranded_population": updated_answers.get("stranded_population"),
        "injured_population": updated_answers.get("injured_population"),
        "evacuation_required": updated_answers.get("evacuation_required", False),
        "volunteer_origin": updated_answers.get("volunteer_origin"),
        "title": f"{updated_answers.get('town', 'Emergency')} {updated_answers.get('disaster_type', 'Disaster')}".strip()
    }

    mission_dict = {
        "title": f"Emergency Response - {updated_answers.get('town', '')} {updated_answers.get('disaster_type', '')}".strip(),
        "destination_name": updated_answers.get("town") or updated_answers.get("district") or "Affected Area",
        "destination_latitude": updated_answers.get("latitude"),
        "destination_longitude": updated_answers.get("longitude"),
        "priority": "CRITICAL" if updated_answers.get("severity") in ["CRITICAL", "HIGH"] else "HIGH",
        "volunteer_origin": updated_answers.get("volunteer_origin")
    }

    full_draft_data = {
        "answers": updated_answers,
        "current_step": next_step,
        "options": options,
        "multi_select": is_multi,
        "is_complete": is_complete,
        "incident": incident_dict,
        "hazards": hazards_list,
        "mission": mission_dict,
        "resource_requirements": res_requirements,
        "inventory_comparison": inv_comparison["inventory_comparison"],
        "shortage_detected": inv_comparison["shortage_detected"],
        "population_estimation": pop_est,
        "progress": DisasterQuestionEngine.compute_progress(updated_answers),
        "emergency_support": updated_answers.get("emergency_support", [])
    }

    now_str = datetime.datetime.utcnow().strftime("%I:%M %p")
    conv_history.append({"role": "user", "content": message, "timestamp": now_str})
    conv_history.append({"role": "assistant", "content": bot_reply, "timestamp": now_str})

    draft.draft_data = json.dumps(full_draft_data)
    draft.conversation_history = json.dumps(conv_history)
    draft.updated_at = datetime.datetime.utcnow()
    db.commit()

    cfg_status = get_llm_config_status()
    return {
        "draft_id": draft.draft_id,
        "session_id": session_id,
        "bot_reply": bot_reply,
        "current_step": next_step,
        "options": options,
        "multi_select": is_multi,
        "is_complete": is_complete,
        "clarification_questions": [ambiguity_message] if ambiguity_message else [],
        "draft_data": full_draft_data,
        "ready_for_preview": is_complete or bool(incident_dict.get("latitude") and area_km2),
        "inventory_comparison": inv_comparison,
        "progress": full_draft_data["progress"],
        "backend_config_error": llm_error or (cfg_status["error"] if not cfg_status["configured"] else None),
        "llm_config": cfg_status
    }

@router.post("/analyze")
def analyze_incident_description(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    text = payload.get("text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required for analysis.")

    provider = get_ai_provider()
    try:
        res = provider.generate_chat_response([], {}, text)
    except Exception as e:
        classified = classify_llm_error(e, os.getenv("LLM_PROVIDER", "gemini"), os.getenv("LLM_MODEL", "gemini-3.8-flash"))
        logger.error(f"[AI INCIDENTS ANALYZE ERROR] {classified}")
        import sys
        sys.stderr.write(f"\n[AI INCIDENTS ANALYZE ERROR] {classified}\n")
        sys.stderr.flush()
        raise HTTPException(status_code=502, detail=classified)
    data = res.model_dump()
    cfg_status = get_llm_config_status()
    if not cfg_status["configured"] and not data.get("backend_config_error"):
        data["backend_config_error"] = cfg_status["error"]
    data["llm_config"] = cfg_status

    # Geocode if location present
    if data["incident"].get("location_text"):
        geo = GeocodingService.resolve_location(data["incident"]["location_text"])
        if geo.get("latitude") and geo.get("longitude") and not geo.get("is_ambiguous"):
            data["incident"]["latitude"] = geo["latitude"]
            data["incident"]["longitude"] = geo["longitude"]
            data["incident"]["address"] = geo["formatted_address"]

    # Resource plan
    pop = data["incident"].get("reported_population") or 500
    req = ResourcePlanningEngine.calculate_requirements(
        disaster_type=data["incident"].get("disaster_type", "Flood"),
        severity=data["incident"].get("severity", "HIGH"),
        affected_area_km2=data["incident"].get("affected_area_km2") or 1.0,
        affected_population=pop,
        stranded_population=data["incident"].get("stranded_population") or 0,
        injured_population=data["incident"].get("injured_population") or 0,
        evacuation_required=bool(data["incident"].get("evacuation_required"))
    )
    inv = ResourcePlanningEngine.compare_with_inventory(db, req)
    data["resource_requirements"] = req
    data["inventory_comparison"] = inv["inventory_comparison"]
    data["shortage_detected"] = inv["shortage_detected"]

    return data

@router.post("/geocode")
def geocode_location(payload: Dict[str, Any] = Body(...)):
    query = payload.get("location", "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="Location query cannot be empty.")
    return GeocodingService.resolve_location(query)

@router.post("/estimate-population")
def estimate_population_api(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    coordinates = payload.get("polygon")
    area_km2 = payload.get("area_km2")
    center_lat = payload.get("center_lat", 11.0168)
    center_lng = payload.get("center_lng", 76.9558)
    radius_meters = payload.get("radius_meters")
    disaster_type = payload.get("disaster_type", "Flood")
    severity = payload.get("severity", "HIGH")
    reported_population = payload.get("reported_population")

    if radius_meters:
        coordinates = PopulationEstimationEngine.generate_circle_polygon(center_lat, center_lng, radius_meters)
        area_km2 = PopulationEstimationEngine.calculate_polygon_area_km2(coordinates)
    elif coordinates:
        area_km2 = PopulationEstimationEngine.calculate_polygon_area_km2(coordinates)

    center, bbox = PopulationEstimationEngine.calculate_center_and_bbox(coordinates or [])
    affected_roads = PopulationEstimationEngine.find_affected_roads(db, coordinates or [], bbox)

    pop_data = PopulationEstimationEngine.estimate_population(
        area_km2=area_km2 or 1.0,
        disaster_type=disaster_type,
        severity=severity,
        reported_population=reported_population
    )

    return {
        "polygon": coordinates,
        "area_km2": area_km2,
        "center": center,
        "bounding_box": bbox,
        "affected_roads": affected_roads,
        "population_estimation": pop_data
    }

@router.post("/plan-resources")
def plan_resources_api(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    req = ResourcePlanningEngine.calculate_requirements(
        disaster_type=payload.get("disaster_type", "Flood"),
        severity=payload.get("severity", "HIGH"),
        affected_area_km2=float(payload.get("affected_area_km2", 1.0)),
        affected_population=int(payload.get("affected_population", 500)),
        stranded_population=int(payload.get("stranded_population", 0)),
        injured_population=int(payload.get("injured_population", 0)),
        evacuation_required=bool(payload.get("evacuation_required", False)),
        disaster_duration_days=int(payload.get("disaster_duration_days", 3))
    )
    inv = ResourcePlanningEngine.compare_with_inventory(db, req)
    return {
        "requirements": req,
        "inventory_comparison": inv["inventory_comparison"],
        "shortage_detected": inv["shortage_detected"],
        "status_banner": inv["status_banner"]
    }

@router.get("/{draft_id}")
def get_incident_draft(draft_id: str, db: Session = Depends(get_db)):
    draft = db.query(IncidentDraft).filter(IncidentDraft.draft_id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Incident draft not found")
    return {
        "draft_id": draft.draft_id,
        "session_id": draft.session_id,
        "status": draft.status,
        "conversation_history": json.loads(draft.conversation_history or "[]"),
        "draft_data": json.loads(draft.draft_data or "{}"),
        "created_at": draft.created_at,
        "updated_at": draft.updated_at
    }

@router.put("/{draft_id}")
def update_incident_draft(
    draft_id: str,
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    draft = db.query(IncidentDraft).filter(IncidentDraft.draft_id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Incident draft not found")

    old_data = draft.draft_data
    draft.draft_data = json.dumps(payload.get("draft_data", {}))
    if "status" in payload:
        draft.status = payload["status"]
    draft.updated_at = datetime.datetime.utcnow()

    # Audit log
    audit = AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Operator",
        action="AI_PLAN_EDITED",
        entity_type="IncidentDraft",
        entity_id=draft_id,
        old_state=old_data,
        new_state=draft.draft_data,
        justification="Human review and adjustment of AI incident draft"
    )
    db.add(audit)
    db.commit()
    manager.broadcast_sync("INCIDENT_CONFIRMED", {"disaster_id": disaster_id, "mission_id": mission_id})

    return {"status": "success", "message": "Incident draft updated."}

@router.post("/confirm")
def confirm_and_create_incident(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    """
    Automatic integration with existing modules upon Operator confirmation:
    1. DisasterEvent
    2. HazardEvents
    3. Relief Mission
    4. Initial Route Plan
    5. Audit Records
    """
    draft_id = payload.get("draft_id")
    incident_data = payload.get("incident", {})
    hazards_data = payload.get("hazards", [])
    mission_data = payload.get("mission", {})
    resources_data = payload.get("resource_requirements", {})

    lat = incident_data.get("latitude")
    lng = incident_data.get("longitude")
    if lat is None or lng is None:
        raise HTTPException(status_code=400, detail="Cannot confirm disaster without confirmed GPS coordinates.")

    disaster_id = f"DIS-{uuid.uuid4().hex[:8].upper()}"

    # Format requested supplies for Mission and Disaster
    req_supplies = []
    if resources_data.get("food"):
        req_supplies.append({"type": "Food", "quantity": resources_data["food"], "unit": "packs"})
    if resources_data.get("water"):
        req_supplies.append({"type": "Water", "quantity": resources_data["water"], "unit": "litres"})
    if resources_data.get("medical_kits"):
        req_supplies.append({"type": "Medical Kits", "quantity": resources_data["medical_kits"], "unit": "boxes"})
    if resources_data.get("emergency_kits"):
        req_supplies.append({"type": "Emergency Kits", "quantity": resources_data["emergency_kits"], "unit": "units"})

    # 1. Create DisasterEvent
    polygon = incident_data.get("affected_polygon", [])
    disaster = DisasterEvent(
        id=disaster_id,
        disaster_type=incident_data.get("disaster_type", "Flood"),
        location_name=incident_data.get("location_text") or incident_data.get("address") or "Emergency Zone",
        latitude=lat,
        longitude=lng,
        severity=incident_data.get("severity", "HIGH"),
        description=incident_data.get("description", "Created via AI Emergency Incident Coordinator"),
        priority=incident_data.get("severity", "HIGH"),
        required_supplies=json.dumps(req_supplies),
        affected_area_km2=float(incident_data.get("affected_area_km2") or 0.0),
        affected_polygon=json.dumps(polygon),
        reported_population=int(incident_data.get("reported_population") or 0),
        estimated_population=int(incident_data.get("estimated_population") or 0),
        status="ACTIVE"
    )
    db.add(disaster)

    # 2. Create Hazards
    created_hazards = []
    for h in hazards_data:
        h_id = f"HAZ-{uuid.uuid4().hex[:8].upper()}"
        haz_event = HazardEvent(
            id=h_id,
            disaster_id=disaster_id,
            hazard_type=h.get("hazard_type", "blocked_road"),
            severity=h.get("severity", "HIGH"),
            confidence=0.92,
            latitude=h.get("latitude") or lat,
            longitude=h.get("longitude") or lng,
            source="AI Coordinator (Operator Confirmed)",
            status="CONFIRMED"
        )
        db.add(haz_event)
        created_hazards.append(h_id)

        # Audit
        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="AI Emergency Incident Coordinator",
            action="HAZARD_CREATED",
            entity_type="HazardEvent",
            entity_id=h_id,
            old_state="{}",
            new_state=json.dumps({"type": haz_event.hazard_type, "severity": haz_event.severity}),
            justification="Automated hazard instantiation from confirmed incident plan"
        ))

    # 3. Create Mission
    mission_id = f"MSN-{uuid.uuid4().hex[:8].upper()}"
    dest_name = mission_data.get("title") or f"Relief Mission - {disaster.location_name}"
    mission = Mission(
        mission_id=mission_id,
        disaster_id=disaster_id,
        title=dest_name,
        destination_name=disaster.location_name,
        destination_lat=lat,
        destination_lng=lng,
        pickup_point_name="Central Logistics Depot",
        pickup_lat=11.0168,
        pickup_lng=76.9558,
        priority=disaster.severity,
        requested_supplies=json.dumps(req_supplies),
        status="PENDING",
        progress_notes=f"Auto-generated by AI Incident Coordinator. Target: {disaster.location_name}."
    )

    # Use volunteer origin if provided, else active regional depot
    vol_origin = incident_data.get("volunteer_origin") or mission_data.get("volunteer_origin")
    default_supply = db.query(Supply).first()
    active_region = db.query(RegionState).filter(RegionState.id == "active").first()
    pickup_name = (default_supply.warehouse_location if default_supply else None) or "Central Logistics Depot"
    pickup_lat = float(default_supply.latitude if default_supply else (active_region.latitude if active_region else 11.0168))
    pickup_lng = float(default_supply.longitude if default_supply else (active_region.longitude if active_region else 76.9558))
    if vol_origin and str(vol_origin).lower() not in ["central logistics depot", "depot"]:
        geo_vol = GeocodingService.resolve_location(str(vol_origin))
        if geo_vol.get("latitude") and geo_vol.get("longitude"):
            pickup_name = geo_vol.get("formatted_address") or str(vol_origin)
            pickup_lat = geo_vol["latitude"]
            pickup_lng = geo_vol["longitude"]
        else:
            pickup_name = str(vol_origin)

    mission.pickup_point_name = pickup_name
    mission.pickup_lat = pickup_lat
    mission.pickup_lng = pickup_lng
    db.add(mission)

    # 4. Generate initial Route Plan from Volunteer Origin to Disaster Zone
    route_dict = HazardAwareVolunteerRoutingService.calculate_volunteer_route(
        db=db,
        volunteer_id=None,
        origin_lat=pickup_lat,
        origin_lng=pickup_lng,
        origin_name=pickup_name,
        destination_lat=lat,
        destination_lng=lng,
        destination_name=disaster.location_name,
        mission_id=mission_id
    )

    if route_dict.get("route_id"):
        mission.route_id = route_dict["route_id"]
        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="HazardAwareVolunteerRoutingService",
            action="ROUTE_CREATED",
            entity_type="RoutePlan",
            entity_id=route_dict["route_id"],
            old_state="{}",
            new_state=json.dumps({"origin": pickup_name, "destination": disaster.location_name, "distance_km": route_dict.get("total_distance_km")}),
            justification="Generated initial hazard-avoiding route from volunteer origin to incident site"
        ))

    # 5. Mark draft as CONFIRMED if draft_id exists
    if draft_id:
        draft = db.query(IncidentDraft).filter(IncidentDraft.draft_id == draft_id).first()
        if draft:
            draft.status = "CONFIRMED"
            draft.updated_at = datetime.datetime.utcnow()

    # 6. Audit Records
    db.add(AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="Command Centre Admin",
        action="INCIDENT_CONFIRMED",
        entity_type="DisasterEvent",
        entity_id=disaster_id,
        old_state="{}",
        new_state=json.dumps({"disaster_id": disaster_id, "mission_id": mission_id}),
        justification="Human operator confirmed AI-generated emergency incident plan"
    ))

    db.add(AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="AI Incident Coordinator Workflow",
        action="DISASTER_CREATED",
        entity_type="DisasterEvent",
        entity_id=disaster_id,
        old_state="{}",
        new_state=json.dumps({"location": disaster.location_name, "severity": disaster.severity}),
        justification="Disaster registry creation"
    ))

    db.add(AuditRecord(
        record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        timestamp=datetime.datetime.utcnow(),
        actor="AI Incident Coordinator Workflow",
        action="MISSION_CREATED",
        entity_type="Mission",
        entity_id=mission_id,
        old_state="{}",
        new_state=json.dumps({"title": mission.title, "priority": mission.priority}),
        justification="Relief mission creation"
    ))

    # 7. Create Alert
    db.add(AlertItem(
        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
        alert_type="CRITICAL_DISASTER",
        severity="CRITICAL" if disaster.severity == "CRITICAL" else "WARNING",
        title=f"Incident Confirmed: {disaster.disaster_type} at {disaster.location_name}",
        message=f"Relief Mission {mission_id} created with initial route. Field responders notified.",
        related_entity_type="DisasterEvent",
        related_entity_id=disaster_id,
        action_url=f"/missions/{mission_id}"
    ))

    db.commit()
    manager.broadcast_sync("INCIDENT_CONFIRMED", {"disaster_id": disaster_id, "mission_id": mission_id})

    return {
        "status": "success",
        "message": "Incident successfully confirmed and registered across all response modules.",
        "disaster_id": disaster_id,
        "mission_id": mission_id,
        "route_id": route_dict.get("route_id"),
        "hazards_created": created_hazards,
        "route_summary": route_dict
    }

# --- Volunteer Routing Endpoints ---

@router.post("/routes/volunteer")
def calculate_volunteer_route_api(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    """
    POST /api/routes/volunteer:
    Calculates hazard-aware safe route for a volunteer from origin to mission destination.
    """
    origin_lat = payload.get("origin_lat")
    origin_lng = payload.get("origin_lng")
    origin_name = payload.get("origin_name", "Volunteer Location")
    dest_lat = payload.get("destination_lat")
    dest_lng = payload.get("destination_lng")
    dest_name = payload.get("destination_name", "Mission Destination")
    volunteer_id = payload.get("volunteer_id")
    mission_id = payload.get("mission_id")

    if origin_lat is None or origin_lng is None or dest_lat is None or dest_lng is None:
        raise HTTPException(status_code=400, detail="origin_lat, origin_lng, destination_lat, destination_lng are all required.")

    return HazardAwareVolunteerRoutingService.calculate_volunteer_route(
        db=db,
        volunteer_id=volunteer_id,
        origin_lat=float(origin_lat),
        origin_lng=float(origin_lng),
        origin_name=origin_name,
        destination_lat=float(dest_lat),
        destination_lng=float(dest_lng),
        destination_name=dest_name,
        mission_id=mission_id
    )

@router.post("/routes/reroute")
def trigger_dynamic_reroute_api(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    route_id = payload.get("route_id")
    reason = payload.get("reason", "Road ahead is currently unsafe due to detected flood")
    if not route_id:
        raise HTTPException(status_code=400, detail="route_id is required.")

    return HazardAwareVolunteerRoutingService.dynamic_reroute_volunteer(
        db=db,
        active_route_id=route_id,
        new_hazard_reason=reason
    )

@router.post("/routes/validate")
def validate_route_safety_api(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    mission_id = payload.get("mission_id")
    route_id = payload.get("route_id")
    vehicle_id = payload.get("vehicle_id")

    mission = db.query(Mission).filter(Mission.mission_id == mission_id).first() if mission_id else None
    route = db.query(RoutePlan).filter(RoutePlan.route_id == route_id).first() if route_id else None

    if not mission:
        dest_lat = payload.get("destination_lat")
        dest_lng = payload.get("destination_lng")
        dest_name = payload.get("destination_name")
        if dest_lat is not None and dest_lng is not None:
            mission = Mission(
                mission_id=f"REQ-{uuid.uuid4().hex[:6]}",
                disaster_id=payload.get("disaster_id") or "UNASSIGNED",
                title=payload.get("title") or "Route Validation Request",
                destination_name=dest_name or "Target Coordinates",
                destination_lat=float(dest_lat),
                destination_lng=float(dest_lng),
                priority=payload.get("priority") or "HIGH",
                requested_supplies=json.dumps(payload.get("requested_supplies") or [])
            )
        else:
            raise HTTPException(
                status_code=404,
                detail="Mission not found for route safety validation. Provide a valid mission_id or destination coordinates."
            )

    res = SafetyEngine.validate_mission_deployment(
        db=db,
        mission=mission,
        route=route,
        vehicle_id=vehicle_id
    )
    return res

@router.post("/hazards/road-impact")
def assess_hazard_road_impact_api(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    segment_id = payload.get("segment_id")
    hazard_type = payload.get("hazard_type", "flooded_road")
    confidence = float(payload.get("confidence", 0.9))

    if not segment_id:
        raise HTTPException(status_code=400, detail="segment_id is required.")

    road = db.query(RoadSegment).filter(RoadSegment.segment_id == segment_id).first()
    if not road:
        raise HTTPException(status_code=404, detail="Road segment not found.")

    is_impassable = confidence >= 0.75 and any(k in hazard_type.lower() for k in ["flood", "block", "collapse", "debris"])
    affected_missions = db.query(Mission).filter(Mission.status.in_(["IN_PROGRESS", "ASSIGNED"])).all()

    impacted_missions = []
    for m in affected_missions:
        if m.route_id:
            rp = db.query(RoutePlan).filter(RoutePlan.route_id == m.route_id).first()
            if rp and segment_id in (rp.segment_ids or ""):
                impacted_missions.append(m.mission_id)

    return {
        "segment_id": segment_id,
        "segment_name": road.name,
        "hazard_type": hazard_type,
        "confidence": confidence,
        "impassable": is_impassable,
        "recommended_status": "BLOCKED" if is_impassable else "WARNING",
        "impacted_active_missions": impacted_missions,
        "requires_operator_confirmation": confidence < 0.8
    }
