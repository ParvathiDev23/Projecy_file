import math
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models.models import Vehicle, Volunteer, Supply

class ResourcePlanningConfig:
    """Configurable resource calculation rules for disaster relief logistics."""
    # Supplies
    MEALS_PER_PERSON_PER_DAY = 3
    DEFAULT_RATION_DAYS = 3
    WATER_LITRES_PER_PERSON_PER_DAY = 3
    PEOPLE_PER_EMERGENCY_KIT = 5
    PEOPLE_PER_MEDICAL_KIT = 25

    # Human resources & fleet
    PEOPLE_PER_VOLUNTEER = 35
    VOLUNTEERS_PER_KM2 = 2
    MIN_VOLUNTEERS = 5

    INJURED_PER_AMBULANCE = 15
    EVACUATION_VEHICLE_CAPACITY = 25
    AREA_KM2_PER_PATROL_VEHICLE = 2.0

class ResourcePlanningEngine:
    """
    Deterministic Resource Planning Engine.
    Calculates exact resource quantities based on disaster impact parameters
    and compares required resources with available database inventory.
    Identifies resource shortages without inventing fake resources.
    """

    @classmethod
    def calculate_requirements(
        cls,
        disaster_type: str,
        severity: str,
        affected_area_km2: float,
        affected_population: int,
        stranded_population: int = 0,
        injured_population: int = 0,
        evacuation_required: bool = False,
        disaster_duration_days: int = 3,
        hazard_type: Optional[str] = None
    ) -> Dict[str, Any]:
        cfg = ResourcePlanningConfig
        sev = (severity or "MEDIUM").upper()
        pop = max(1, affected_population)
        days = max(1, disaster_duration_days)

        # Severity multipliers
        sev_multiplier = 1.3 if sev == "CRITICAL" else (1.15 if sev == "HIGH" else 1.0)

        # 1. Food calculation (packets)
        food_required = int(math.ceil(pop * cfg.MEALS_PER_PERSON_PER_DAY * days * (1.1 if evacuation_required else 1.0)))

        # 2. Drinking water (litres)
        water_required = int(math.ceil(pop * cfg.WATER_LITRES_PER_PERSON_PER_DAY * days))

        # 3. Medical kits
        med_kits = int(math.ceil(pop / cfg.PEOPLE_PER_MEDICAL_KIT)) + injured_population
        if sev == "CRITICAL":
            med_kits = int(math.ceil(med_kits * 1.25))

        # 4. Emergency kits
        emergency_kits = int(math.ceil(pop / cfg.PEOPLE_PER_EMERGENCY_KIT))

        # 5. Ambulances
        if injured_population > 0:
            ambulances = int(math.ceil(injured_population / cfg.INJURED_PER_AMBULANCE))
        elif sev == "CRITICAL":
            ambulances = 2
        elif sev == "HIGH":
            ambulances = 1
        else:
            ambulances = 0

        # 6. Rescue / Transport Vehicles (excluding ambulances)
        vehicles = 0
        if evacuation_required and stranded_population > 0:
            vehicles += int(math.ceil(stranded_population / cfg.EVACUATION_VEHICLE_CAPACITY))
        elif evacuation_required:
            vehicles += int(math.ceil((pop * 0.2) / cfg.EVACUATION_VEHICLE_CAPACITY))

        # Area patrol / supply dispatch vehicles
        patrol_vehicles = int(math.ceil(max(0.5, affected_area_km2) / cfg.AREA_KM2_PER_PATROL_VEHICLE))
        vehicles += patrol_vehicles
        if sev == "CRITICAL":
            vehicles = max(vehicles, 3)
        else:
            vehicles = max(vehicles, 1)

        # 7. Volunteers
        volunteers = int(math.ceil(pop / cfg.PEOPLE_PER_VOLUNTEER)) + int(math.ceil(affected_area_km2 * cfg.VOLUNTEERS_PER_KM2))
        volunteers = max(cfg.MIN_VOLUNTEERS, int(math.ceil(volunteers * sev_multiplier)))

        return {
            "vehicles": vehicles,
            "ambulances": ambulances,
            "volunteers": volunteers,
            "food": food_required,
            "water": water_required,
            "medical_kits": med_kits,
            "emergency_kits": emergency_kits
        }

    @classmethod
    def compare_with_inventory(
        cls,
        db: Session,
        requirements: Dict[str, int]
    ) -> Dict[str, Any]:
        """
        Compares calculated requirements against live database records.
        Calculates available count and exact shortages.
        """
        # 1. Vehicles in DB
        available_vehicles_query = db.query(Vehicle).filter(Vehicle.availability == "AVAILABLE")
        all_avail_vehicles = available_vehicles_query.all()

        avail_ambulances = sum(1 for v in all_avail_vehicles if "ambulance" in (v.vehicle_type or "").lower())
        avail_general_vehicles = len(all_avail_vehicles) - avail_ambulances

        # 2. Volunteers in DB
        avail_volunteers = db.query(Volunteer).filter(Volunteer.availability == "AVAILABLE").count()

        # 3. Supplies in DB
        avail_food = sum(
            s.quantity for s in db.query(Supply).filter(
                Supply.item_type.ilike("%food%"),
                Supply.availability_status == "AVAILABLE"
            ).all()
        )
        avail_water = sum(
            s.quantity for s in db.query(Supply).filter(
                Supply.item_type.ilike("%water%"),
                Supply.availability_status == "AVAILABLE"
            ).all()
        )
        avail_medical = sum(
            s.quantity for s in db.query(Supply).filter(
                Supply.item_type.ilike("%medic%"),
                Supply.availability_status == "AVAILABLE"
            ).all()
        )
        avail_emergency = sum(
            s.quantity for s in db.query(Supply).filter(
                (Supply.item_type.ilike("%emergency%") | Supply.item_type.ilike("%kit%")),
                Supply.availability_status == "AVAILABLE"
            ).all()
        )

        comparison = {
            "vehicles": {
                "required": requirements.get("vehicles", 0),
                "available": avail_general_vehicles,
                "shortage": max(0, requirements.get("vehicles", 0) - avail_general_vehicles),
                "unit": "units"
            },
            "ambulances": {
                "required": requirements.get("ambulances", 0),
                "available": avail_ambulances,
                "shortage": max(0, requirements.get("ambulances", 0) - avail_ambulances),
                "unit": "units"
            },
            "volunteers": {
                "required": requirements.get("volunteers", 0),
                "available": avail_volunteers,
                "shortage": max(0, requirements.get("volunteers", 0) - avail_volunteers),
                "unit": "personnel"
            },
            "food": {
                "required": requirements.get("food", 0),
                "available": avail_food,
                "shortage": max(0, requirements.get("food", 0) - avail_food),
                "unit": "packets"
            },
            "water": {
                "required": requirements.get("water", 0),
                "available": avail_water,
                "shortage": max(0, requirements.get("water", 0) - avail_water),
                "unit": "litres"
            },
            "medical_kits": {
                "required": requirements.get("medical_kits", 0),
                "available": avail_medical,
                "shortage": max(0, requirements.get("medical_kits", 0) - avail_medical),
                "unit": "kits"
            },
            "emergency_kits": {
                "required": requirements.get("emergency_kits", 0),
                "available": avail_emergency,
                "shortage": max(0, requirements.get("emergency_kits", 0) - avail_emergency),
                "unit": "kits"
            }
        }

        shortages = [k for k, v in comparison.items() if v["shortage"] > 0]
        shortage_detected = len(shortages) > 0

        return {
            "inventory_comparison": comparison,
            "shortage_detected": shortage_detected,
            "shortage_resources": shortages,
            "status_banner": "SHORTAGE DETECTED" if shortage_detected else "ALL RESOURCES AVAILABLE IN INVENTORY"
        }
