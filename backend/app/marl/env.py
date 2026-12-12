import json
import math
import random
from typing import Dict, List, Tuple, Any, Optional

class DisasterMultiAgentEnv:
    """
    Ray RLlib-compatible Multi-Agent Environment abstraction for disaster relief logistics.
    Follows IEEE Paper Section III-E & IV-C:
    Agents: Heterogeneous relief agents including relief trucks, ambulances, drones, supply vans, volunteer teams.
    State space: Agent coordinates, current capacity, active mission, local road risks, destination demands.
    Action space:
      0: Select optimal destination / accept mission
      1: Advance to next road segment along hazard-aware route
      2: Hold position / wait for safety clearance
      3: Complete delivery & release mission
      4: Request dynamic reassignment
    Cooperative Reward:
      R = w_time * R_time + w_safety * R_safety + w_utilization * R_utilization + w_completion * R_completion
    """

    def __init__(
        self,
        num_vehicles: int = 5,
        num_volunteers: int = 6,
        w_time: float = 1.0,
        w_safety: float = 2.5,
        w_utilization: float = 1.2,
        w_completion: float = 5.0
    ):
        self.w_time = w_time
        self.w_safety = w_safety
        self.w_utilization = w_utilization
        self.w_completion = w_completion

        self.agents: List[str] = []
        self.vehicle_agents = [f"VEH_AGENT_{i+1}" for i in range(num_vehicles)]
        self.volunteer_agents = [f"VOL_AGENT_{i+1}" for i in range(num_volunteers)]
        self.agents.extend(self.vehicle_agents)
        self.agents.extend(self.volunteer_agents)

        self.state: Dict[str, Dict[str, Any]] = {}
        self.step_count = 0
        self.reset()

    def reset(self) -> Dict[str, Dict[str, Any]]:
        self.step_count = 0
        self.state.clear()

        for a_id in self.vehicle_agents:
            self.state[a_id] = {
                "type": "Vehicle",
                "lat": 11.0168 + random.uniform(-0.02, 0.02),
                "lng": 76.9558 + random.uniform(-0.02, 0.02),
                "capacity": round(random.uniform(2.5, 8.0), 1),
                "remaining_capacity": round(random.uniform(2.0, 7.5), 1),
                "current_mission": None,
                "status": "AVAILABLE"
            }

        for a_id in self.volunteer_agents:
            self.state[a_id] = {
                "type": "Volunteer",
                "lat": 11.0168 + random.uniform(-0.02, 0.02),
                "lng": 76.9558 + random.uniform(-0.02, 0.02),
                "skills": ["First Aid", "Heavy Vehicle Driver"],
                "current_mission": None,
                "status": "AVAILABLE"
            }

        return self.get_observations()

    def get_observations(self) -> Dict[str, Dict[str, Any]]:
        obs = {}
        for a_id in self.agents:
            obs[a_id] = {
                "agent_id": a_id,
                "type": self.state[a_id]["type"],
                "coordinates": [self.state[a_id]["lat"], self.state[a_id]["lng"]],
                "status": self.state[a_id]["status"],
                "current_mission": self.state[a_id]["current_mission"]
            }
        return obs

    def step(self, actions: Dict[str, int]) -> Tuple[Dict[str, Any], Dict[str, float], Dict[str, bool], Dict[str, Any]]:
        self.step_count += 1
        rewards = {}
        dones = {}
        info = {}

        for a_id, action in actions.items():
            r_time = 0.0
            r_safety = 0.0
            r_util = 0.0
            r_comp = 0.0

            if action == 0: # Accept mission
                self.state[a_id]["status"] = "ASSIGNED"
                r_util += 1.0
            elif action == 1: # Traverse safe road
                r_time += 0.5
                r_safety += 1.0 # Reward for avoiding blocked segments
            elif action == 2: # Wait/hold
                r_time -= 0.2
            elif action == 3: # Complete mission
                self.state[a_id]["status"] = "AVAILABLE"
                self.state[a_id]["current_mission"] = None
                r_comp += 2.0
                r_util += 0.5
            elif action == 4: # Request dynamic reassignment due to hazard
                r_safety += 1.5 # Prudent avoidance of hazard

            tot_r = (self.w_time * r_time) + (self.w_safety * r_safety) + (self.w_utilization * r_util) + (self.w_completion * r_comp)
            rewards[a_id] = round(tot_r, 3)
            dones[a_id] = (self.step_count >= 50)

        dones["__all__"] = (self.step_count >= 50)
        return self.get_observations(), rewards, dones, info
