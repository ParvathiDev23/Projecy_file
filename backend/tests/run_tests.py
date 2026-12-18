import os
import sys
import tempfile

_test_db_path = os.path.join(tempfile.gettempdir(), "disaster_relief_unit_tests.db")
if os.path.exists(_test_db_path):
    os.remove(_test_db_path)
os.environ["DISASTER_TEST_DB"] = f"sqlite:///{_test_db_path}"

from backend.tests.test_backend import (
    test_health_check,
    test_disaster_crud,
    test_road_network_and_routing,
    test_safety_rule_engine,
    test_marl_coordination,
    test_offline_synchronization,
    test_section_44_end_to_end_scenario
)
from backend.tests.test_ai_incident_coordinator import (
    test_scenario_1_natural_language_extraction,
    test_scenario_2_ambiguous_location,
    test_scenario_3_exact_coordinate_input,
    test_scenario_4_affected_polygon_calculation,
    test_scenario_5_population_estimation,
    test_scenario_6_resource_calculation,
    test_scenario_7_inventory_shortage,
    test_scenario_8_disaster_creation,
    test_scenario_9_mission_creation,
    test_scenario_10_volunteer_origin_capture,
    test_scenario_11_flooded_road_avoidance,
    test_scenario_12_blocked_road_avoidance,
    test_scenario_13_safe_alternate_route,
    test_scenario_14_dynamic_rerouting,
    test_scenario_15_no_safe_route_condition,
    test_scenario_16_human_confirmation,
    test_scenario_17_audit_logging,
    test_scenario_18_ai_provider_failure,
    test_scenario_19_invalid_ai_json,
    test_scenario_20_no_sample_data,
    test_scenario_21_backend_only_env_llm_key
)
from backend.tests.test_conversational_coordinator import (
    test_initial_question_clean,
    test_refresh_persistence,
    test_full_section_36_conversational_flow,
    test_earthquake_question_flow,
    test_audit_logs_recorded
)

def run_all():
    tests = [
        ("Health Check", test_health_check),
        ("Disaster CRUD", test_disaster_crud),
        ("Road Network & Routing", test_road_network_and_routing),
        ("Safety Rule Engine (8 Rules)", test_safety_rule_engine),
        ("MARL Resource Coordination", test_marl_coordination),
        ("Offline Synchronization", test_offline_synchronization),
        ("Section 44 End-to-End Scenario (22 steps)", test_section_44_end_to_end_scenario),
        ("AI Coordinator 1: Natural Language Extraction", test_scenario_1_natural_language_extraction),
        ("AI Coordinator 2: Ambiguous Location", test_scenario_2_ambiguous_location),
        ("AI Coordinator 3: Exact Coordinates", test_scenario_3_exact_coordinate_input),
        ("AI Coordinator 4: Affected Polygon Area", test_scenario_4_affected_polygon_calculation),
        ("AI Coordinator 5: Population Estimation", test_scenario_5_population_estimation),
        ("AI Coordinator 6: Resource Rules Engine", test_scenario_6_resource_calculation),
        ("AI Coordinator 7: Inventory Shortage Comparison", test_scenario_7_inventory_shortage),
        ("AI Coordinator 8: Disaster Entity Creation", test_scenario_8_disaster_creation),
        ("AI Coordinator 9: Relief Mission Creation", test_scenario_9_mission_creation),
        ("AI Coordinator 10: Volunteer Origin Capture", test_scenario_10_volunteer_origin_capture),
        ("AI Coordinator 11: Flooded Road Avoidance", test_scenario_11_flooded_road_avoidance),
        ("AI Coordinator 12: Blocked Road Avoidance", test_scenario_12_blocked_road_avoidance),
        ("AI Coordinator 13: Safe Alternate Route", test_scenario_13_safe_alternate_route),
        ("AI Coordinator 14: Dynamic Rerouting", test_scenario_14_dynamic_rerouting),
        ("AI Coordinator 15: No-Safe-Route Hard Constraint", test_scenario_15_no_safe_route_condition),
        ("AI Coordinator 16: Human Confirmation Workflow", test_scenario_16_human_confirmation),
        ("AI Coordinator 17: Audit Event Logging", test_scenario_17_audit_logging),
        ("AI Coordinator 18: AI Failure Fallback", test_scenario_18_ai_provider_failure),
        ("AI Coordinator 19: Pydantic Validation", test_scenario_19_invalid_ai_json),
        ("AI Coordinator 20: Production DB Zero-Sample Data", test_scenario_20_no_sample_data),
        ("AI Coordinator 21: Backend-Only LLM Key & Config Error Handling", test_scenario_21_backend_only_env_llm_key),
        ("Conversational Coordinator: Initial Question & Zero Sample Data", test_initial_question_clean),
        ("Conversational Coordinator: Refresh Persistence", test_refresh_persistence),
        ("Conversational Coordinator: Full Section 36 Flood Flow", test_full_section_36_conversational_flow),
        ("Conversational Coordinator: Earthquake Dynamic Flow", test_earthquake_question_flow),
        ("Conversational Coordinator: Audit Records Validation", test_audit_logs_recorded),
    ]

    print("==================================================")
    print("RUNNING DISASTER RELIEF SYSTEM BACKEND TEST SUITE")
    print("==================================================")
    passed = 0
    failed = 0

    for name, func in tests:
        try:
            func()
            print(f"  [PASS] {name}")
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {name}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("==================================================")
    print(f"RESULTS: {passed} PASSED, {failed} FAILED")
    print("==================================================")
    if failed > 0:
        sys.exit(1)

if __name__ == "__main__":
    run_all()
