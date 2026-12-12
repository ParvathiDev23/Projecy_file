import math
import json
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from backend.app.models.models import RoadSegment

EARTH_RADIUS_KM = 6371.0

def point_in_polygon(lat: float, lng: float, polygon: List[List[float]]) -> bool:
    """Ray casting algorithm to determine if a point (lat, lng) is inside a polygon."""
    if len(polygon) < 3:
        return False
    num_vertices = len(polygon)
    x, y = lng, lat
    inside = False

    p1x, p1y = polygon[0][1], polygon[0][0]
    for i in range(num_vertices + 1):
        p2x, p2y = polygon[i % num_vertices][1], polygon[i % num_vertices][0]
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y

    return inside

class PopulationEstimationEngine:
    """
    Geospatial Affected-Area Analysis & Deterministic Population Estimation Engine.
    Converts radius / polygon into GeoJSON, computes bounding box, area in km²,
    detects affected road network segments, and estimates affected/high-risk populations.
    """

    @classmethod
    def generate_circle_polygon(
        cls, center_lat: float, center_lng: float, radius_meters: float, num_points: int = 24
    ) -> List[List[float]]:
        """Generates a closed geodesic polygon approximating a circular radius around center."""
        coords = []
        radius_km = radius_meters / 1000.0
        r_rad = radius_km / EARTH_RADIUS_KM
        center_lat_rad = math.radians(center_lat)
        center_lng_rad = math.radians(center_lng)

        for i in range(num_points):
            bearing = (2 * math.pi * i) / num_points
            lat_rad = math.asin(
                math.sin(center_lat_rad) * math.cos(r_rad) +
                math.cos(center_lat_rad) * math.sin(r_rad) * math.cos(bearing)
            )
            lng_rad = center_lng_rad + math.atan2(
                math.sin(bearing) * math.sin(r_rad) * math.cos(center_lat_rad),
                math.cos(r_rad) - math.sin(center_lat_rad) * math.sin(lat_rad)
            )
            coords.append([round(math.degrees(lat_rad), 6), round(math.degrees(lng_rad), 6)])

        # Close the loop
        coords.append(coords[0])
        return coords

    @classmethod
    def calculate_polygon_area_km2(cls, coordinates: List[List[float]]) -> float:
        """
        Calculates surface area in km² of a geographic polygon [[lat, lng], ...].
        Uses spherical projected planar approximation for localized disaster zones.
        """
        if len(coordinates) < 3:
            return 0.0

        # Mean latitude for longitude scaling
        mean_lat = sum(p[0] for p in coordinates) / len(coordinates)
        lat_scale = (math.pi / 180.0) * EARTH_RADIUS_KM
        lng_scale = (math.pi / 180.0) * EARTH_RADIUS_KM * math.cos(math.radians(mean_lat))

        projected = []
        for p in coordinates:
            x = p[1] * lng_scale
            y = p[0] * lat_scale
            projected.append((x, y))

        # Shoelace formula
        area = 0.0
        n = len(projected)
        for i in range(n):
            j = (i + 1) % n
            area += projected[i][0] * projected[j][1]
            area -= projected[j][0] * projected[i][1]

        area = abs(area) / 2.0
        return round(area, 2)

    @classmethod
    def calculate_center_and_bbox(
        cls, coordinates: List[List[float]]
    ) -> Tuple[List[float], Dict[str, float]]:
        if not coordinates:
            return [11.0168, 76.9558], {"min_lat": 0, "min_lng": 0, "max_lat": 0, "max_lng": 0}

        lats = [p[0] for p in coordinates]
        lngs = [p[1] for p in coordinates]

        center = [round(sum(lats) / len(lats), 6), round(sum(lngs) / len(lngs), 6)]
        bbox = {
            "min_lat": round(min(lats), 6),
            "min_lng": round(min(lngs), 6),
            "max_lat": round(max(lats), 6),
            "max_lng": round(max(lngs), 6)
        }
        return center, bbox

    @classmethod
    def find_affected_roads(
        cls, db: Session, coordinates: List[List[float]], bbox: Dict[str, float]
    ) -> List[Dict[str, Any]]:
        """Identifies road segments from the road graph that fall within or intersect the affected polygon."""
        affected = []
        if not db or not coordinates:
            return affected

        all_roads = db.query(RoadSegment).all()
        for r in all_roads:
            # Check bounding box first for fast rejection
            in_bbox = (
                (bbox["min_lat"] <= r.start_lat <= bbox["max_lat"] and bbox["min_lng"] <= r.start_lng <= bbox["max_lng"]) or
                (bbox["min_lat"] <= r.end_lat <= bbox["max_lat"] and bbox["min_lng"] <= r.end_lng <= bbox["max_lng"])
            )
            if in_bbox:
                # Point-in-polygon check for start or end node
                if point_in_polygon(r.start_lat, r.start_lng, coordinates) or point_in_polygon(r.end_lat, r.end_lng, coordinates):
                    affected.append({
                        "segment_id": r.segment_id,
                        "name": r.name,
                        "start_node": r.start_node,
                        "end_node": r.end_node,
                        "availability": r.availability,
                        "risk_score": r.risk_score
                    })
        return affected

    @classmethod
    def estimate_population(
        cls,
        area_km2: float,
        disaster_type: str,
        severity: str,
        reported_population: Optional[int] = None,
        base_density_per_km2: float = 1800.0
    ) -> Dict[str, Any]:
        """
        Calculates estimated affected population using:
        Affected Area + Geospatial Density Model + Disaster Type + Severity
        """
        sev = (severity or "MEDIUM").upper()
        dtype = (disaster_type or "Flood").title()

        # Severity impact ratios
        severity_factors = {
            "CRITICAL": 0.85,
            "HIGH": 0.65,
            "MEDIUM": 0.45,
            "LOW": 0.20
        }
        s_factor = severity_factors.get(sev, 0.50)

        # Disaster vulnerability multipliers
        disaster_multipliers = {
            "Flood": 1.1,
            "Cyclone": 1.25,
            "Earthquake": 1.4,
            "Landslide": 0.7,
            "Fire": 0.8,
            "Structural Failure": 0.6
        }
        d_factor = disaster_multipliers.get(dtype, 1.0)

        # Pure geospatial estimation
        effective_area = max(0.2, area_km2)
        raw_estimate = effective_area * base_density_per_km2 * s_factor * d_factor
        estimated_affected = int(round(raw_estimate))
        high_risk_ratio = 0.35 if sev == "CRITICAL" else (0.25 if sev == "HIGH" else 0.15)
        high_risk_estimate = int(round(estimated_affected * high_risk_ratio))

        # Verified vs estimated population clarity
        user_provided = reported_population is not None and reported_population > 0

        return {
            "area_km2": area_km2,
            "estimated_affected_population": estimated_affected,
            "high_risk_population": high_risk_estimate,
            "reported_population": reported_population if user_provided else None,
            "is_estimated": True,
            "label": "Estimated affected population" if not user_provided else "User reported (Verified)",
            "density_used_per_km2": base_density_per_km2,
            "methodology": f"Area ({area_km2:.2f} km²) × Regional Density ({base_density_per_km2:.0f}/km²) × Severity factor ({s_factor}) × Disaster factor ({d_factor})"
        }
