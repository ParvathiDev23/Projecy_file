import datetime
from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.database.database import Base

class DisasterEvent(Base):
    __tablename__ = "disaster_events"

    id = Column(String(64), primary_key=True, index=True)
    disaster_type = Column(String(64), nullable=False) # Flood, Cyclone, Earthquake, Landslide, Structural Failure, Other
    location_name = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    severity = Column(String(32), default="MEDIUM") # LOW, MEDIUM, HIGH, CRITICAL
    description = Column(Text, default="")
    priority = Column(String(32), default="HIGH") # LOW, MEDIUM, HIGH, CRITICAL
    required_supplies = Column(Text, default="[]") # JSON string list
    affected_area_km2 = Column(Float, default=0.0)
    affected_polygon = Column(Text, default="[]") # JSON string GeoJSON polygon coordinates [[lat, lng], ...]
    reported_population = Column(Integer, default=0)
    estimated_population = Column(Integer, default=0)
    status = Column(String(32), default="ACTIVE") # ACTIVE, MONITORING, CONTAINED, RESOLVED, ARCHIVED
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    hazards = relationship("HazardEvent", back_populates="disaster", cascade="all, delete-orphan")
    missions = relationship("Mission", back_populates="disaster", cascade="all, delete-orphan")

class RoadSegment(Base):
    __tablename__ = "road_segments"

    segment_id = Column(String(64), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    start_node = Column(String(64), nullable=False)
    end_node = Column(String(64), nullable=False)
    start_lat = Column(Float, nullable=False)
    start_lng = Column(Float, nullable=False)
    end_lat = Column(Float, nullable=False)
    end_lng = Column(Float, nullable=False)
    distance_km = Column(Float, default=1.0)
    estimated_time_min = Column(Float, default=2.0)
    risk_score = Column(Float, default=0.0) # 0.0 safe, 1.0 extreme
    availability = Column(String(32), default="OPEN") # OPEN, RISKY, BLOCKED, UNKNOWN
    road_type = Column(String(64), default="ARTERIAL") # HIGHWAY, ARTERIAL, LOCAL, BRIDGE, UNPAVED
    capacity_tonnes = Column(Float, default=10.0)
    geometry = Column(Text, default="[]") # JSON list of [lat, lng] coordinates along street curve
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    hazards = relationship("HazardEvent", back_populates="affected_segment")

class HazardEvent(Base):
    __tablename__ = "hazard_events"

    id = Column(String(64), primary_key=True, index=True)
    disaster_id = Column(String(64), ForeignKey("disaster_events.id", ondelete="SET NULL"), nullable=True)
    hazard_type = Column(String(64), nullable=False) # flood_water, debris, blocked_road, damaged_structure, fallen_tree
    severity = Column(String(32), default="HIGH") # LOW, MEDIUM, HIGH, CRITICAL
    confidence = Column(Float, default=0.85)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    source = Column(String(64), default="AI detection") # AI detection, Manual report, Map observation, Sensor, Other
    image_url = Column(String(512), nullable=True)
    observation_time = Column(DateTime, default=datetime.datetime.utcnow)
    affected_road_segment_id = Column(String(64), ForeignKey("road_segments.segment_id", ondelete="SET NULL"), nullable=True)
    status = Column(String(32), default="UNCONFIRMED") # UNCONFIRMED, CONFIRMED, REJECTED, RESOLVED, ACTIVE
    reviewed_by = Column(String(128), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    disaster = relationship("DisasterEvent", back_populates="hazards")
    affected_segment = relationship("RoadSegment", back_populates="hazards")

class Volunteer(Base):
    __tablename__ = "volunteers"

    volunteer_id = Column(String(64), primary_key=True, index=True)
    name = Column(String(128), nullable=False)
    phone = Column(String(64), default="")
    skills = Column(Text, default="[]") # JSON list of skill strings
    current_location = Column(String(255), default="Command Station")
    latitude = Column(Float, default=11.0168)
    longitude = Column(Float, default=76.9558)
    availability = Column(String(32), default="AVAILABLE") # AVAILABLE, ASSIGNED, BUSY, OFFLINE
    current_mission_id = Column(String(64), nullable=True)
    status = Column(String(32), default="ACTIVE")
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class Vehicle(Base):
    __tablename__ = "vehicles"

    vehicle_id = Column(String(64), primary_key=True, index=True)
    vehicle_name = Column(String(128), nullable=False)
    vehicle_type = Column(String(64), nullable=False) # Relief Truck, Ambulance, Drone, Supply Van, Other
    capacity_tonnes = Column(Float, default=3.5)
    current_location = Column(String(255), default="Central Logistics Hub")
    latitude = Column(Float, default=11.0168)
    longitude = Column(Float, default=76.9558)
    fuel_level = Column(Float, default=100.0) # Percentage
    availability = Column(String(32), default="AVAILABLE") # AVAILABLE, ASSIGNED, MAINTENANCE, UNAVAILABLE
    current_mission_id = Column(String(64), nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class Supply(Base):
    __tablename__ = "supplies"

    supply_id = Column(String(64), primary_key=True, index=True)
    item_type = Column(String(64), nullable=False) # Food, Water, Medicine, Emergency Kits, Blankets, Other
    name = Column(String(128), nullable=False)
    quantity = Column(Integer, default=100)
    unit = Column(String(32), default="units") # packs, litres, boxes, units
    warehouse_location = Column(String(255), default="Central Depot A")
    latitude = Column(Float, default=11.0168)
    longitude = Column(Float, default=76.9558)
    expiry_date = Column(String(64), nullable=True)
    availability_status = Column(String(32), default="AVAILABLE") # AVAILABLE, RESERVED, DEPLETED
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class RoutePlan(Base):
    __tablename__ = "route_plans"

    route_id = Column(String(64), primary_key=True, index=True)
    mission_id = Column(String(64), nullable=True)
    origin_name = Column(String(255), nullable=False)
    origin_lat = Column(Float, nullable=False)
    origin_lng = Column(Float, nullable=False)
    destination_name = Column(String(255), nullable=False)
    destination_lat = Column(Float, nullable=False)
    destination_lng = Column(Float, nullable=False)
    segment_ids = Column(Text, default="[]") # JSON list of segment_id strings
    waypoint_coordinates = Column(Text, default="[]") # JSON list of [lat, lng]
    total_distance_km = Column(Float, default=0.0)
    estimated_time_min = Column(Float, default=0.0)
    total_risk_score = Column(Float, default=0.0)
    status = Column(String(32), default="ACTIVE") # ACTIVE, INVALIDATED, ALTERNATIVE, COMPLETED, HISTORICAL
    route_type = Column(String(64), default="RISK_AWARE") # RISK_AWARE, SHORTEST_PATH_BASELINE, MARL_OPTIMIZED
    invalidation_reason = Column(Text, nullable=True)
    previous_route_id = Column(String(64), nullable=True)
    affected_hazards = Column(Text, default="[]") # JSON list of hazard descriptions
    safety_validated = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Mission(Base):
    __tablename__ = "missions"

    mission_id = Column(String(64), primary_key=True, index=True)
    disaster_id = Column(String(64), ForeignKey("disaster_events.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    destination_name = Column(String(255), nullable=False)
    destination_lat = Column(Float, nullable=False)
    destination_lng = Column(Float, nullable=False)
    pickup_point_name = Column(String(255), default="Supply Depot 1")
    pickup_lat = Column(Float, default=11.0168)
    pickup_lng = Column(Float, default=76.9558)
    priority = Column(String(32), default="HIGH") # LOW, MEDIUM, HIGH, CRITICAL
    requested_supplies = Column(Text, default="[]") # JSON list of {type, quantity, unit}
    assigned_vehicle_id = Column(String(64), ForeignKey("vehicles.vehicle_id", ondelete="SET NULL"), nullable=True)
    assigned_volunteers = Column(Text, default="[]") # JSON list of volunteer IDs
    route_id = Column(String(64), ForeignKey("route_plans.route_id", ondelete="SET NULL"), nullable=True)
    status = Column(String(32), default="PENDING") # PENDING, ASSIGNED, IN_PROGRESS, REASSIGNED, PAUSED, COMPLETED, CANCELLED
    progress_notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    disaster = relationship("DisasterEvent", back_populates="missions")
    vehicle = relationship("Vehicle")
    route = relationship("RoutePlan")

class SyncEvent(Base):
    __tablename__ = "sync_events"

    event_id = Column(String(64), primary_key=True, index=True)
    device_id = Column(String(128), default="FIELD-DEVICE-01")
    logical_timestamp = Column(Integer, default=1)
    entity_type = Column(String(64), nullable=False) # Mission, HazardEvent, RoadSegment, Volunteer, Vehicle
    entity_id = Column(String(64), nullable=False)
    action = Column(String(32), default="UPDATE") # CREATE, UPDATE, DELETE, OVERRIDE
    payload = Column(Text, default="{}") # JSON payload
    synchronization_status = Column(String(32), default="SYNCED") # PENDING, SYNCED, CONFLICT, FAILED
    conflict_reason = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class AuditRecord(Base):
    __tablename__ = "audit_records"

    record_id = Column(String(64), primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    actor = Column(String(128), default="Command Centre Admin")
    action = Column(String(128), nullable=False)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False)
    old_state = Column(Text, default="{}") # JSON
    new_state = Column(Text, default="{}") # JSON
    justification = Column(Text, default="")

class AlertItem(Base):
    __tablename__ = "alert_items"

    alert_id = Column(String(64), primary_key=True, index=True)
    alert_type = Column(String(64), nullable=False) # NEW_HAZARD, ROAD_BLOCKED, ROUTE_INVALIDATED, REASSIGNMENT, CRITICAL_DISASTER, VEHICLE_UNAVAILABLE, VOLUNTEER_UNAVAILABLE, SUPPLY_SHORTAGE, SYNC_CONFLICT
    severity = Column(String(32), default="WARNING") # INFO, WARNING, CRITICAL
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    related_entity_type = Column(String(64), default="")
    related_entity_id = Column(String(64), default="")
    is_read = Column(Boolean, default=False)
    action_url = Column(String(255), default="")
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

# Alias Alert to AlertItem for compatibility
Alert = AlertItem

class IncidentDraft(Base):
    __tablename__ = "incident_drafts"

    draft_id = Column(String(64), primary_key=True, index=True)
    session_id = Column(String(64), index=True, default="default")
    status = Column(String(32), default="IN_PROGRESS") # IN_PROGRESS, READY_FOR_REVIEW, CONFIRMED, DISCARDED
    conversation_history = Column(Text, default="[]") # JSON list of messages
    draft_data = Column(Text, default="{}") # Structured JSON
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class RegionState(Base):
    __tablename__ = "region_states"

    id = Column(String(32), primary_key=True, default="active")
    city_name = Column(String(255), default="Coimbatore, Tamil Nadu, India")
    latitude = Column(Float, default=11.0168)
    longitude = Column(Float, default=76.9558)
    weather_json = Column(Text, default="{}")
    last_feed_sync = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
