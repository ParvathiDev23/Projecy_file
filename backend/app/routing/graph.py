import math
import networkx as nx
from typing import Dict, List, Tuple, Optional, Any
from sqlalchemy.orm import Session
from backend.app.models.models import RoadSegment

def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0 # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

class RoadNetworkGraph:
    """
    Graph representation G = (V,E) of the road transportation network.
    Vertices V: Road intersections and hubs with GPS coordinates.
    Edges E: Road segments with physical distance, travel time, availability, and risk score.
    """
    def __init__(self):
        self.graph = nx.DiGraph()
        self.nodes_data: Dict[str, Dict[str, float]] = {}
        self.segments_data: Dict[str, Dict[str, Any]] = {}

    def load_from_db(self, db: Session):
        self.graph.clear()
        self.nodes_data.clear()
        self.segments_data.clear()

        segments = db.query(RoadSegment).all()
        for seg in segments:
            # Register nodes
            self.nodes_data[seg.start_node] = {"lat": seg.start_lat, "lng": seg.start_lng}
            self.nodes_data[seg.end_node] = {"lat": seg.end_lat, "lng": seg.end_lng}

            # Register segment
            self.segments_data[seg.segment_id] = {
                "name": seg.name,
                "start_node": seg.start_node,
                "end_node": seg.end_node,
                "distance_km": seg.distance_km,
                "estimated_time_min": seg.estimated_time_min,
                "risk_score": seg.risk_score,
                "availability": seg.availability,
                "road_type": seg.road_type,
                "capacity_tonnes": seg.capacity_tonnes,
                "start_lat": seg.start_lat,
                "start_lng": seg.start_lng,
                "end_lat": seg.end_lat,
                "end_lng": seg.end_lng
            }

            # Add forward edge
            self.graph.add_edge(
                seg.start_node,
                seg.end_node,
                segment_id=seg.segment_id,
                distance=seg.distance_km,
                time=seg.estimated_time_min,
                risk=seg.risk_score,
                availability=seg.availability,
                name=seg.name
            )

            # Two-way roads for disaster network
            self.graph.add_edge(
                seg.end_node,
                seg.start_node,
                segment_id=seg.segment_id,
                distance=seg.distance_km,
                time=seg.estimated_time_min,
                risk=seg.risk_score,
                availability=seg.availability,
                name=seg.name
            )

    def find_nearest_node(self, lat: float, lng: float) -> str:
        """Finds the graph vertex closest to arbitrary geographic coordinates."""
        best_node = None
        min_dist = float('inf')
        for node_id, coords in self.nodes_data.items():
            d = haversine_distance_km(lat, lng, coords["lat"], coords["lng"])
            if d < min_dist:
                min_dist = d
                best_node = node_id
        return best_node
