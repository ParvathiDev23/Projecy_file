import json
import uuid
import heapq
from typing import Dict, List, Tuple, Optional, Any
from sqlalchemy.orm import Session
from backend.app.routing.graph import RoadNetworkGraph
from backend.app.models.models import RoutePlan, HazardEvent, RoadSegment

class RoutingEngine:
    """
    Hazard-Aware Routing Engine implementing Dijkstra & A* pathfinding
    over G=(V,E) as formulated in IEEE Section III-D:
    RouteCost = w_distance * distance + w_time * estimated_time + w_risk * risk
    Segments with availability == 'BLOCKED' are completely impassable (infinite cost).
    """

    @classmethod
    def calculate_cost(
        cls,
        edge_data: Dict[str, Any],
        route_type: str = "RISK_AWARE",
        w_distance: float = 1.0,
        w_time: float = 1.5,
        w_risk: float = 8.0
    ) -> float:
        availability = str(edge_data.get("availability", "OPEN")).upper()
        if availability in ["BLOCKED", "FLOODED", "CLOSED", "UNSAFE", "IMPASSABLE"]:
            return float('inf')

        distance = edge_data.get("distance", 1.0)
        travel_time = edge_data.get("time", 2.0)
        risk = edge_data.get("risk", 0.0)

        if availability in ["RISKY", "WARNING"]:
            # Risky / warning roads carry a heavy penalty factor
            risk = max(risk, 0.7) * 2.0

        if route_type == "SHORTEST_PATH_BASELINE":
            # Classical baseline: considers only physical distance
            return distance

        # Risk-aware formulation
        cost = (w_distance * distance) + (w_time * travel_time) + (w_risk * risk * 10.0)
        return cost

    @classmethod
    def find_path(
        cls,
        graph_obj: RoadNetworkGraph,
        start_node: str,
        end_node: str,
        route_type: str = "RISK_AWARE",
        w_distance: float = 1.0,
        w_time: float = 1.5,
        w_risk: float = 8.0
    ) -> Optional[Tuple[List[str], List[str], float, float, float]]:
        """
        Dijkstra search on graph.
        Returns: (node_path, segment_path, total_distance, total_time, total_risk)
        """
        if start_node not in graph_obj.graph or end_node not in graph_obj.graph:
            return None

        if start_node == end_node:
            return [start_node], [], 0.0, 0.0, 0.0

        # priority queue: (cumulative_cost, current_node, path_nodes, path_edges)
        pq = [(0.0, start_node, [start_node], [])]
        visited_costs = {start_node: 0.0}

        while pq:
            current_cost, u, node_path, edge_path = heapq.heappop(pq)

            if u == end_node:
                # Calculate real totals
                tot_dist = 0.0
                tot_time = 0.0
                tot_risk = 0.0
                for seg_id in edge_path:
                    sdata = graph_obj.segments_data.get(seg_id, {})
                    tot_dist += sdata.get("distance_km", 0.0)
                    tot_time += sdata.get("estimated_time_min", 0.0)
                    tot_risk += sdata.get("risk_score", 0.0)
                
                avg_risk = (tot_risk / len(edge_path)) if edge_path else 0.0
                return node_path, edge_path, round(tot_dist, 2), round(tot_time, 1), round(avg_risk, 3)

            if current_cost > visited_costs.get(u, float('inf')):
                continue

            for v in graph_obj.graph.neighbors(u):
                edge_dict = graph_obj.graph[u][v]
                edge_cost = cls.calculate_cost(
                    edge_dict,
                    route_type=route_type,
                    w_distance=w_distance,
                    w_time=w_time,
                    w_risk=w_risk
                )

                if edge_cost == float('inf'):
                    continue # Blocked road segment

                new_cost = current_cost + edge_cost
                if new_cost < visited_costs.get(v, float('inf')):
                    visited_costs[v] = new_cost
                    seg_id = edge_dict.get("segment_id")
                    heapq.heappush(pq, (new_cost, v, node_path + [v], edge_path + [seg_id]))

        return None # No feasible path available (e.g. all connections blocked)

    @classmethod
    def generate_route_plan(
        cls,
        db: Session,
        origin_name: str,
        origin_lat: float,
        origin_lng: float,
        destination_name: str,
        destination_lat: float,
        destination_lng: float,
        mission_id: Optional[str] = None,
        route_type: str = "RISK_AWARE",
        w_distance: float = 1.0,
        w_time: float = 1.5,
        w_risk: float = 8.0
    ) -> RoutePlan:
        graph_obj = RoadNetworkGraph()
        graph_obj.load_from_db(db)

        start_node = graph_obj.find_nearest_node(origin_lat, origin_lng)
        end_node = graph_obj.find_nearest_node(destination_lat, destination_lng)

        route_id = f"RTE-{uuid.uuid4().hex[:8].upper()}"

        result = cls.find_path(
            graph_obj,
            start_node=start_node,
            end_node=end_node,
            route_type=route_type,
            w_distance=w_distance,
            w_time=w_time,
            w_risk=w_risk
        )

        waypoints = [[origin_lat, origin_lng]]
        affected_hazards = []

        if result:
            node_path, segment_path, total_dist, total_time, avg_risk = result
            for n in node_path:
                coord = graph_obj.nodes_data.get(n)
                if coord:
                    waypoints.append([coord["lat"], coord["lng"]])
            waypoints.append([destination_lat, destination_lng])

            # Gather hazards along the route segments
            if segment_path:
                hazards = db.query(HazardEvent).filter(
                    HazardEvent.affected_road_segment_id.in_(segment_path),
                    HazardEvent.status.in_(["CONFIRMED", "UNCONFIRMED", "ACTIVE"])
                ).all()
                for h in hazards:
                    affected_hazards.append({
                        "hazard_id": h.id,
                        "type": h.hazard_type,
                        "severity": h.severity,
                        "confidence": h.confidence,
                        "segment_id": h.affected_road_segment_id
                    })

            status = "ACTIVE"
            safety_validated = True
        else:
            segment_path = []
            waypoints = [[origin_lat, origin_lng], [destination_lat, destination_lng]]
            total_dist = float('inf')
            total_time = float('inf')
            avg_risk = 1.0
            status = "INVALIDATED"
            safety_validated = False

        plan = RoutePlan(
            route_id=route_id,
            mission_id=mission_id,
            origin_name=origin_name,
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            destination_name=destination_name,
            destination_lat=destination_lat,
            destination_lng=destination_lng,
            segment_ids=json.dumps(segment_path),
            waypoint_coordinates=json.dumps(waypoints),
            total_distance_km=total_dist if total_dist != float('inf') else 999.9,
            estimated_time_min=total_time if total_time != float('inf') else 999.9,
            total_risk_score=avg_risk,
            status=status,
            route_type=route_type,
            affected_hazards=json.dumps(affected_hazards),
            safety_validated=safety_validated
        )

        db.add(plan)
        db.commit()
        db.refresh(plan)
        return plan
