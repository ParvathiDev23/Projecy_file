import asyncio
import json
import os
import sys

os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"

import requests
import websockets

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:5173"
WS_URL = "ws://127.0.0.1:8000/ws"

http = requests.Session()
http.trust_env = False


def run_live_e2e():
    print("=" * 64)
    print("RUNNING LIVE END-TO-END SYSTEM VERIFICATION")
    print("=" * 64)

    # 1. Frontend + Backend Health
    r_fe = http.get(FRONTEND_URL, timeout=10)
    assert r_fe.status_code == 200, f"Frontend returned {r_fe.status_code}"
    r_health = http.get(f"{BACKEND_URL}/api/health", timeout=10)
    assert r_health.status_code == 200 and r_health.json()["status"] == "online"
    print("  [PASS] 1. Frontend & Backend Health")

    # 2. Live WebSocket Ping + Broadcast Check
    async def _check_ws():
        async with websockets.connect(WS_URL, open_timeout=5, proxy=None) as ws:
            await ws.send("LIVE_E2E_PING")
            raw = await asyncio.wait_for(ws.recv(), timeout=5)
            msg = json.loads(raw)
            assert msg["type"] == "PONG" and msg["payload"] == "LIVE_E2E_PING"

            http.post(f"{BACKEND_URL}/api/live/sync-external-feeds", json={"include_usgs": True, "include_gdacs": True}, timeout=30)
            raw_bcast = await asyncio.wait_for(ws.recv(), timeout=10)
            bcast = json.loads(raw_bcast)
            assert bcast["type"] == "FEEDS_SYNCED"

    asyncio.run(_check_ws())
    print("  [PASS] 2. WebSocket Connection & Live Feed Broadcast")

    # 3. Dynamic City Switch (Chennai) -> Real OSM Streets + Facilities + Weather
    r_chennai = http.post(
        f"{BACKEND_URL}/api/live/bootstrap-region",
        json={"city": "Chennai, Tamil Nadu, India", "include_operational_scenario": True, "sync_feeds": True},
        timeout=60,
    )
    assert r_chennai.status_code == 200, r_chennai.text
    chennai_data = r_chennai.json()
    assert chennai_data["road_segments_loaded"] >= 5
    assert chennai_data["feeds"]["weather"]["temperature_c"] is not None
    print(f"  [PASS] 3. Dynamic City Switch -> Chennai ({chennai_data['road_segments_loaded']} OSM streets)")

    # 4. Restore Coimbatore & Verify Initial Real Data
    r_cbe = http.post(
        f"{BACKEND_URL}/api/live/bootstrap-region",
        json={"city": "Coimbatore, Tamil Nadu, India", "include_operational_scenario": True, "sync_feeds": True},
        timeout=60,
    )
    assert r_cbe.status_code == 200, r_cbe.text
    cbe_data = r_cbe.json()
    assert cbe_data["road_segments_loaded"] >= 5
    scen = cbe_data["scenario"]
    assert scen["active_mission_id"] and scen["pending_mission_id"] and scen["pending_hazard_id"]
    print(f"  [PASS] 4. Coimbatore OSM Bootstrap ({cbe_data['road_segments_loaded']} streets, USGS+GDACS+OpenMeteo)")

    # 5. Live YOLOv8 Vision Inference on Bundled Field Sample + Convert to Hazard
    r_samples = http.get(f"{BACKEND_URL}/api/detection/samples", timeout=10)
    assert r_samples.status_code == 200 and len(r_samples.json()) > 0
    sample_file = r_samples.json()[0]["filename"]
    r_det = http.post(
        f"{BACKEND_URL}/api/detection/run-sample",
        json={"filename": sample_file, "latitude": 11.0168, "longitude": 76.9558},
        timeout=30,
    )
    assert r_det.status_code == 200, r_det.text
    dets = r_det.json()
    if dets:
        if dets[0].get("annotated_image_url"):
            r_img = http.get(f"{BACKEND_URL}{dets[0]['annotated_image_url']}", timeout=10)
            assert r_img.status_code == 200
        r_conv = http.post(f"{BACKEND_URL}/api/detection/convert-to-hazard", json=dets[0], timeout=10)
        assert r_conv.status_code == 200 and r_conv.json()["status"] == "success"
    print(f"  [PASS] 5. YOLOv8 Real Image Inference ({len(dets)} detections on {sample_file})")

    # 6. Hazard Confirmation -> Dynamic Re-routing
    r_conf_haz = http.put(
        f"{BACKEND_URL}/api/hazards/{scen['pending_hazard_id']}/confirm",
        json={"action": "CONFIRM", "review_notes": "Live E2E confirmed blockage", "block_road": True},
        timeout=15,
    )
    assert r_conf_haz.status_code == 200, r_conf_haz.text
    haz_res = r_conf_haz.json()
    assert haz_res["status"] == "success"
    assert haz_res["dynamic_rerouting_triggered"] is True
    print(f"  [PASS] 6. Hazard Confirm -> Dynamic Reroute Triggered ({len(haz_res['reroute_details'])} mission)")

    # 7. MARL Coordination Recommendation + Dispatch with Safety Check
    r_marl_st = http.get(f"{BACKEND_URL}/api/coordination/status", timeout=10)
    assert r_marl_st.status_code == 200 and r_marl_st.json()["coordination_available"] is True
    r_marl = http.post(f"{BACKEND_URL}/api/coordination/recommend/{scen['pending_mission_id']}", timeout=15)
    assert r_marl.status_code == 200, r_marl.text
    marl_rec = r_marl.json()
    assert marl_rec["selected_vehicle_id"] is not None
    assert marl_rec["selected_vehicle_name"] is not None
    r_assign = http.post(
        f"{BACKEND_URL}/api/missions/{scen['pending_mission_id']}/assign",
        json={
            "assigned_vehicle_id": marl_rec["selected_vehicle_id"],
            "assigned_volunteers": marl_rec["selected_volunteer_ids"],
            "generate_route": True,
        },
        timeout=15,
    )
    assert r_assign.status_code == 200, r_assign.text
    assert r_assign.json()["safety_validation"]["valid"] is True
    print(f"  [PASS] 7. MARL Optimization + Safety-Validated Dispatch ({marl_rec['selected_vehicle_id']})")

    # 8. Live Gemini AI Incident Coordinator Analysis + Guided Flow + Confirm
    r_cfg = http.get(f"{BACKEND_URL}/api/ai/incidents/config-status", timeout=10)
    assert r_cfg.status_code == 200 and r_cfg.json()["configured"] is True
    r_analyze = http.post(
        f"{BACKEND_URL}/api/ai/incidents/analyze",
        json={"text": "Severe flooding near Peelamedu Coimbatore, 350 people affected, 40 stranded, roads blocked."},
        timeout=30,
    )
    assert r_analyze.status_code == 200, r_analyze.text
    an_data = r_analyze.json()
    assert an_data["incident"]["latitude"] is not None
    assert an_data["resource_requirements"]["food"] > 0

    sess = "live_e2e_session"
    http.post(f"{BACKEND_URL}/api/ai/incidents/new", json={"session_id": sess}, timeout=10)
    for msg in ["Coimbatore", "Peelamedu", "Flood", "High", "2 km radius", "350", "40", "Yes, roads are flooded", "Yes, urgent medical help needed", "Yes", "Food, Drinking water", "Central Logistics Depot"]:
        r_chat = http.post(f"{BACKEND_URL}/api/ai/incidents/chat", json={"session_id": sess, "message": msg}, timeout=30)
        assert r_chat.status_code == 200, r_chat.text
    final_draft = r_chat.json()
    assert final_draft["is_complete"] is True
    r_conf_inc = http.post(
        f"{BACKEND_URL}/api/ai/incidents/confirm",
        json={
            "draft_id": final_draft["draft_id"],
            "incident": final_draft["draft_data"]["incident"],
            "hazards": final_draft["draft_data"]["hazards"],
            "mission": final_draft["draft_data"]["mission"],
            "resource_requirements": final_draft["draft_data"]["resource_requirements"],
        },
        timeout=15,
    )
    assert r_conf_inc.status_code == 200 and r_conf_inc.json()["status"] == "success"
    print(f"  [PASS] 8. Live Gemini AI Coordinator + Guided Flow + Confirm ({r_conf_inc.json()['disaster_id']})")

    # 9. Volunteer Routing + Offline Sync + Analytics/Evaluation/Audit
    r_vol_rt = http.post(
        f"{BACKEND_URL}/api/routes/volunteer",
        json={
            "origin_lat": 11.0168,
            "origin_lng": 76.9558,
            "origin_name": "Gandhipuram Hub",
            "destination_lat": 11.0280,
            "destination_lng": 77.0040,
            "destination_name": "Peelamedu",
        },
        timeout=15,
    )
    assert r_vol_rt.status_code == 200 and r_vol_rt.json()["is_safe_route_available"] is True

    r_sync = http.post(
        f"{BACKEND_URL}/api/sync",
        json={
            "device_id": "LIVE-E2E-TABLET",
            "events": [
                {
                    "device_id": "LIVE-E2E-TABLET",
                    "logical_timestamp": 999999999,
                    "entity_type": "Mission",
                    "entity_id": scen["active_mission_id"],
                    "action": "UPDATE",
                    "payload": {"progress_notes": "Live E2E tablet check-in confirmed"},
                }
            ],
        },
        timeout=10,
    )
    assert r_sync.status_code == 200 and r_sync.json()["synced"] == 1

    r_an = http.get(f"{BACKEND_URL}/api/analytics", timeout=10)
    r_ev = http.get(f"{BACKEND_URL}/api/evaluation", timeout=10)
    r_aud = http.get(f"{BACKEND_URL}/api/audit", timeout=10)
    assert r_an.status_code == 200 and r_an.json()["roads"]["total"] >= 5
    assert r_ev.status_code == 200 and r_ev.json()["routing_metrics"]["evaluated_routes_count"] >= 2
    assert r_aud.status_code == 200 and len(r_aud.json()) >= 3
    print("  [PASS] 9. Volunteer Routing, Offline Sync, Analytics, Evaluation & Audit")

    # 10. Re-bootstrap clean Coimbatore baseline so UI starts cleanly populated
    r_restore = http.post(
        f"{BACKEND_URL}/api/live/bootstrap-region",
        json={"city": "Coimbatore, Tamil Nadu, India", "include_operational_scenario": True, "sync_feeds": True},
        timeout=60,
    )
    assert r_restore.status_code == 200
    print("  [PASS] 10. Restored Live Coimbatore State for Browser Verification")
    print("=" * 64)
    print("ALL 10 LIVE END-TO-END CHECKS PASSED!")
    print("=" * 64)


if __name__ == "__main__":
    try:
        run_live_e2e()
    except Exception as exc:
        print(f"\n[LIVE E2E FAILED]: {exc}")
        sys.exit(1)
