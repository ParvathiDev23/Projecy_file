from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import datetime

# --- Disaster Schemas ---
class DisasterBase(BaseModel):
    disaster_type: str = Field(..., description="Flood, Cyclone, Earthquake, Landslide, Structural Failure, Other")
    location_name: str
    latitude: float
    longitude: float
    severity: str = Field("MEDIUM", description="LOW, MEDIUM, HIGH, CRITICAL")
    description: Optional[str] = ""
    priority: str = Field("HIGH", description="LOW, MEDIUM, HIGH, CRITICAL")
    required_supplies: Optional[List[Dict[str, Any]]] = []
    affected_area_km2: Optional[float] = 0.0
    affected_polygon: Optional[List[List[float]]] = []
    reported_population: Optional[int] = 0
    estimated_population: Optional[int] = 0
    status: str = Field("ACTIVE", description="ACTIVE, MONITORING, CONTAINED, RESOLVED, ARCHIVED")

class DisasterCreate(DisasterBase):
    pass

class DisasterUpdate(BaseModel):
    disaster_type: Optional[str] = None
    location_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    severity: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = None
    required_supplies: Optional[List[Dict[str, Any]]] = None
    affected_area_km2: Optional[float] = None
    affected_polygon: Optional[List[List[float]]] = None
    reported_population: Optional[int] = None
    estimated_population: Optional[int] = None
    status: Optional[str] = None

class DisasterResponse(DisasterBase):
    id: str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    hazard_count: Optional[int] = 0
    mission_count: Optional[int] = 0

    class Config:
        from_attributes = True

# --- Hazard Schemas ---
class HazardBase(BaseModel):
    disaster_id: Optional[str] = None
    hazard_type: str = Field(..., description="flood_water, debris, blocked_road, damaged_structure, fallen_tree")
    severity: str = Field("HIGH", description="LOW, MEDIUM, HIGH, CRITICAL")
    confidence: float = 0.85
    latitude: float
    longitude: float
    source: str = Field("AI detection", description="AI detection, Manual report, Map observation, Sensor, Other")
    image_url: Optional[str] = None
    affected_road_segment_id: Optional[str] = None
    status: str = Field("UNCONFIRMED", description="UNCONFIRMED, CONFIRMED, REJECTED, RESOLVED, ACTIVE")

class HazardCreate(HazardBase):
    pass

class HazardConfirmReject(BaseModel):
    action: str = Field(..., description="CONFIRM or REJECT")
    review_notes: Optional[str] = ""
    reviewer: Optional[str] = "Admin Operator"
    block_road: Optional[bool] = True

class HazardResponse(HazardBase):
    id: str
    observation_time: datetime.datetime
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime.datetime] = None
    review_notes: Optional[str] = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True

# --- Road Segment Schemas ---
class RoadSegmentBase(BaseModel):
    name: str
    start_node: str
    end_node: str
    start_lat: float
    start_lng: float
    end_lat: float
    end_lng: float
    distance_km: float = 1.0
    estimated_time_min: float = 2.0
    risk_score: float = 0.0
    availability: str = Field("OPEN", description="OPEN, RISKY, BLOCKED, UNKNOWN")
    road_type: str = "ARTERIAL"
    capacity_tonnes: float = 10.0
    geometry: Optional[List[List[float]]] = []

class RoadSegmentCreate(RoadSegmentBase):
    segment_id: str

class RoadStatusUpdate(BaseModel):
    availability: str = Field(..., description="OPEN, RISKY, BLOCKED, UNKNOWN")
    risk_score: Optional[float] = None
    reason: Optional[str] = "Manual operator adjustment"
    trigger_reroute: bool = True

class RoadSegmentResponse(RoadSegmentBase):
    segment_id: str
    updated_at: datetime.datetime

    class Config:
        from_attributes = True

# --- Route Schemas ---
class RouteGenerateRequest(BaseModel):
    origin_name: str
    origin_lat: float
    origin_lng: float
    destination_name: str
    destination_lat: float
    destination_lng: float
    mission_id: Optional[str] = None
    vehicle_id: Optional[str] = None
    route_type: str = Field("RISK_AWARE", description="RISK_AWARE or SHORTEST_PATH_BASELINE or MARL_OPTIMIZED")
    w_distance: float = 1.0
    w_time: float = 1.5
    w_risk: float = 5.0

class RoutePlanResponse(BaseModel):
    route_id: str
    mission_id: Optional[str] = None
    origin_name: str
    origin_lat: float
    origin_lng: float
    destination_name: str
    destination_lat: float
    destination_lng: float
    segment_ids: List[str]
    waypoint_coordinates: List[List[float]]
    total_distance_km: float
    estimated_time_min: float
    total_risk_score: float
    status: str
    route_type: str
    invalidation_reason: Optional[str] = None
    previous_route_id: Optional[str] = None
    affected_hazards: List[Dict[str, Any]] = []
    safety_validated: bool
    created_at: datetime.datetime

    class Config:
        from_attributes = True

class DynamicRerouteResult(BaseModel):
    triggered: bool
    mission_id: str
    previous_route: Optional[RoutePlanResponse] = None
    new_route: Optional[RoutePlanResponse] = None
    reason_for_change: str
    distance_delta_km: float = 0.0
    time_delta_min: float = 0.0
    risk_delta: float = 0.0
    safety_validation: Dict[str, Any]

# --- Mission Schemas ---
class MissionBase(BaseModel):
    disaster_id: str
    title: str
    destination_name: str
    destination_lat: float
    destination_lng: float
    pickup_point_name: Optional[str] = "Supply Hub A"
    pickup_lat: Optional[float] = 11.0168
    pickup_lng: Optional[float] = 76.9558
    priority: str = Field("HIGH", description="LOW, MEDIUM, HIGH, CRITICAL")
    requested_supplies: Optional[List[Dict[str, Any]]] = []

class MissionCreate(MissionBase):
    pass

class MissionAssignRequest(BaseModel):
    assigned_vehicle_id: Optional[str] = None
    assigned_volunteers: Optional[List[str]] = []
    generate_route: bool = True

class MissionStatusUpdate(BaseModel):
    status: str = Field(..., description="PENDING, ASSIGNED, IN_PROGRESS, REASSIGNED, PAUSED, COMPLETED, CANCELLED")
    progress_notes: Optional[str] = None

class MissionResponse(MissionBase):
    mission_id: str
    assigned_vehicle_id: Optional[str] = None
    assigned_volunteers: List[str] = []
    route_id: Optional[str] = None
    status: str
    progress_notes: Optional[str] = ""
    created_at: datetime.datetime
    updated_at: datetime.datetime
    route: Optional[RoutePlanResponse] = None

    class Config:
        from_attributes = True

# --- Volunteer Schemas ---
class VolunteerBase(BaseModel):
    name: str
    phone: Optional[str] = ""
    skills: Optional[List[str]] = []
    current_location: Optional[str] = "Command Station"
    latitude: float = 11.0168
    longitude: float = 76.9558
    availability: str = Field("AVAILABLE", description="AVAILABLE, ASSIGNED, BUSY, OFFLINE")
    current_mission_id: Optional[str] = None
    status: str = "ACTIVE"

class VolunteerCreate(VolunteerBase):
    volunteer_id: Optional[str] = None

class VolunteerResponse(VolunteerBase):
    volunteer_id: str
    updated_at: datetime.datetime

    class Config:
        from_attributes = True

# --- Vehicle Schemas ---
class VehicleBase(BaseModel):
    vehicle_name: str
    vehicle_type: str = Field(..., description="Relief Truck, Ambulance, Drone, Supply Van, Other")
    capacity_tonnes: float = 3.5
    current_location: Optional[str] = "Central Logistics Hub"
    latitude: float = 11.0168
    longitude: float = 76.9558
    fuel_level: float = 100.0
    availability: str = Field("AVAILABLE", description="AVAILABLE, ASSIGNED, MAINTENANCE, UNAVAILABLE")
    current_mission_id: Optional[str] = None

class VehicleCreate(VehicleBase):
    vehicle_id: Optional[str] = None

class VehicleResponse(VehicleBase):
    vehicle_id: str
    updated_at: datetime.datetime

    class Config:
        from_attributes = True

# --- Supply Schemas ---
class SupplyBase(BaseModel):
    item_type: str = Field(..., description="Food, Water, Medicine, Emergency Kits, Blankets, Other")
    name: str
    quantity: int = 100
    unit: str = "units"
    warehouse_location: Optional[str] = "Central Depot A"
    latitude: float = 11.0168
    longitude: float = 76.9558
    expiry_date: Optional[str] = None
    availability_status: str = "AVAILABLE"

class SupplyCreate(SupplyBase):
    supply_id: Optional[str] = None

class SupplyResponse(SupplyBase):
    supply_id: str
    updated_at: datetime.datetime

    class Config:
        from_attributes = True

# --- AI Detection Schemas ---
class DetectionResult(BaseModel):
    detection_id: str
    disaster_id: Optional[str] = None
    hazard_type: str
    confidence: float
    image_location: Optional[str] = None
    latitude: float
    longitude: float
    observed_at: datetime.datetime
    affected_road_segment: Optional[str] = None
    bounding_box: Optional[Dict[str, float]] = None # xmin, ymin, xmax, ymax
    annotated_image_url: Optional[str] = None
    model_version: str = "YOLOv8 Nano (Ultralytics)"
    is_simulated: bool = False

# --- Offline Sync Schemas ---
class SyncEventCreate(BaseModel):
    device_id: str = "FIELD-DEVICE-01"
    logical_timestamp: int
    entity_type: str
    entity_id: str
    action: str = "UPDATE"
    payload: Dict[str, Any]

class SyncBatchRequest(BaseModel):
    device_id: str
    events: List[SyncEventCreate]

class SyncResolveRequest(BaseModel):
    event_id: str
    resolution: str = Field(..., description="ACCEPT_REMOTE, KEEP_LOCAL, MANUAL_MERGE")
    merged_payload: Optional[Dict[str, Any]] = None

class SyncEventResponse(BaseModel):
    event_id: str
    device_id: str
    logical_timestamp: int
    entity_type: str
    entity_id: str
    action: str
    payload: Dict[str, Any]
    synchronization_status: str
    conflict_reason: Optional[str] = None
    resolved_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True

# --- Safety Rule Validation Schema ---
class SafetyValidationResult(BaseModel):
    valid: bool
    violations: List[str]
    warnings: List[str]
    checked_rules: List[str]
    timestamp: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)

# --- Alert Schema ---
class AlertResponse(BaseModel):
    alert_id: str
    alert_type: str
    severity: str
    title: str
    message: str
    related_entity_type: str
    related_entity_id: str
    is_read: bool
    action_url: str
    timestamp: datetime.datetime

    class Config:
        from_attributes = True

# --- Audit Schema ---
class AuditResponse(BaseModel):
    record_id: str
    timestamp: datetime.datetime
    actor: str
    action: str
    entity_type: str
    entity_id: str
    old_state: Dict[str, Any]
    new_state: Dict[str, Any]
    justification: str

    class Config:
        from_attributes = True

# --- MARL Coordination Schemas ---
class MARLStateObservation(BaseModel):
    agent_id: str
    agent_type: str # Vehicle, Volunteer
    location: List[float]
    remaining_capacity: float
    current_mission: Optional[str] = None
    road_risks: Dict[str, float] = {}

class MARLActionRequest(BaseModel):
    mission_id: str
    candidate_vehicles: List[str]
    candidate_volunteers: List[str]
    mode: str = "COOPERATIVE_OPTIMIZATION" # RLlib Policy or Functional Simulation

class MARLCoordinationResult(BaseModel):
    mission_id: str
    selected_vehicle_id: Optional[str] = None
    selected_vehicle_name: Optional[str] = None
    selected_volunteer_ids: List[str] = []
    recommended_route_type: str
    reward_components: Dict[str, float]
    total_reward: float
    weights: Optional[Dict[str, float]] = None
    policy_type: str = "MARL Multi-Agent Policy (RLlib Interface)"
    explanation: str
