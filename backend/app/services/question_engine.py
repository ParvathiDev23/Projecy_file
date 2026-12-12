import re
from typing import Dict, Any, List, Optional, Tuple

DISASTER_OPTIONS = [
    {"type": "Flood", "label": "🌊 Flood"},
    {"type": "Earthquake", "label": "🌎 Earthquake"},
    {"type": "Cyclone", "label": "🌀 Cyclone"},
    {"type": "Landslide", "label": "⛰️ Landslide"},
    {"type": "Forest Fire", "label": "🔥 Forest Fire"},
    {"type": "Urban Fire", "label": "🔥 Urban Fire"},
    {"type": "Tsunami", "label": "🌊 Tsunami"},
    {"type": "Heavy Rain / Storm", "label": "🌧️ Heavy Rain / Storm"},
    {"type": "Tornado", "label": "🌪️ Tornado"},
    {"type": "Extreme Heat", "label": "☀️ Extreme Heat"},
    {"type": "Extreme Cold", "label": "❄️ Extreme Cold"},
    {"type": "Industrial / Chemical Accident", "label": "🏭 Industrial / Chemical Accident"},
    {"type": "Building Collapse", "label": "🏗️ Building Collapse"},
    {"type": "Other Emergency", "label": "🚨 Other Emergency"},
]

# Disaster Question Flow Definitions
DISASTER_FLOWS = {
    "Flood": [
        {
            "id": "severity",
            "question": "How severe is the flooding?",
            "options": ["Low", "Moderate", "High", "Critical"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["500 m radius", "1 km radius", "2 km radius", "5 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "Approximately how many people are affected?",
            "options": []
        },
        {
            "id": "stranded_population",
            "question": "How many people are stranded or need evacuation?",
            "options": []
        },
        {
            "id": "road_hazards",
            "question": "Are any roads currently flooded or blocked?",
            "options": ["Yes, roads are flooded", "Yes, roads are blocked", "No, roads are clear"]
        },
        {
            "id": "medical_assistance",
            "question": "Are there people who need immediate medical assistance?",
            "options": ["Yes, urgent medical help needed", "Minor injuries only", "No medical help needed"]
        },
        {
            "id": "evacuation_required",
            "question": "Is evacuation required?",
            "options": ["Yes", "No"]
        },
        {
            "id": "immediate_assistance",
            "question": "What emergency support is needed immediately?",
            "options": ["Food", "Drinking water", "Shelter", "Medical", "Evacuation"],
            "multi_select": True
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the relief team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ],
    "Earthquake": [
        {
            "id": "severity",
            "question": "How severe was the earthquake impact in this area?",
            "options": ["Low", "Moderate", "High", "Critical"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["500 m radius", "1 km radius", "2 km radius", "5 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "How many people are affected?",
            "options": []
        },
        {
            "id": "building_damage",
            "question": "Are any buildings damaged or collapsed?",
            "options": ["Yes, multiple buildings collapsed", "Partial structural damage", "No collapsed buildings"]
        },
        {
            "id": "trapped_people",
            "question": "Are people trapped inside buildings?",
            "options": ["Yes, people are trapped", "None reported trapped"]
        },
        {
            "id": "injured_population",
            "question": "How many injured people are reported?",
            "options": []
        },
        {
            "id": "missing_people",
            "question": "Are there missing people reported?",
            "options": ["Yes, missing persons reported", "None reported"]
        },
        {
            "id": "road_hazards",
            "question": "Are roads blocked or damaged?",
            "options": ["Yes, blocked by debris", "Cracked/Damaged bridges", "Roads are passable"]
        },
        {
            "id": "evacuation_required",
            "question": "Is evacuation required?",
            "options": ["Yes", "No"]
        },
        {
            "id": "immediate_assistance",
            "question": "What emergency support is needed immediately?",
            "options": ["Food", "Drinking water", "Shelter", "Medical", "Evacuation"],
            "multi_select": True
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the response team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ],
    "Cyclone": [
        {
            "id": "severity",
            "question": "How severe is the cyclone impact?",
            "options": ["Low", "Moderate", "High", "Critical"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["1 km radius", "2 km radius", "5 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "Approximately how many people are affected?",
            "options": []
        },
        {
            "id": "evacuation_required",
            "question": "Is evacuation required?",
            "options": ["Yes", "No"]
        },
        {
            "id": "wind_damage",
            "question": "Are there reports of heavy flooding, high winds, or fallen trees?",
            "options": ["Severe flooding & fallen trees", "Heavy wind damage", "Fallen power poles", "Minor damage"]
        },
        {
            "id": "infrastructure_damage",
            "question": "Is there significant building or power infrastructure damage?",
            "options": ["Power grid down", "Roof/Building collapse", "Minor damage"]
        },
        {
            "id": "road_hazards",
            "question": "Are any main roads or bridges blocked?",
            "options": ["Yes, blocked by trees/debris", "Flooded roads", "Passable"]
        },
        {
            "id": "medical_assistance",
            "question": "Are there medical emergencies or injured persons?",
            "options": ["Yes, medical help needed", "No major injuries"]
        },
        {
            "id": "immediate_assistance",
            "question": "What emergency support is needed immediately?",
            "options": ["Food", "Drinking water", "Shelter", "Medical", "Evacuation"],
            "multi_select": True
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the response team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ],
    "Landslide": [
        {
            "id": "severity",
            "question": "How severe is the landslide?",
            "options": ["Low", "Moderate", "High", "Critical"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["500 m radius", "1 km radius", "2 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "How many people are affected in the area?",
            "options": []
        },
        {
            "id": "building_damage",
            "question": "Are any houses or buildings affected or buried?",
            "options": ["Yes, houses buried", "Structural damage", "No houses affected"]
        },
        {
            "id": "trapped_people",
            "question": "Are there people trapped under debris?",
            "options": ["Yes, people trapped", "None trapped"]
        },
        {
            "id": "injured_population",
            "question": "How many injured people are reported?",
            "options": []
        },
        {
            "id": "road_hazards",
            "question": "Is road access blocked or are there unstable slopes?",
            "options": ["Complete road blockage", "Unstable active slopes", "Partial access"]
        },
        {
            "id": "immediate_assistance",
            "question": "What rescue support is required?",
            "options": ["Heavy equipment", "Search & Rescue", "Medical", "Food", "Shelter"]
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the response team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ],
    "Forest Fire": [
        {
            "id": "severity",
            "question": "What is the fire severity and spread status?",
            "options": ["Contained", "Moderate", "Spreading rapidly", "Critical / Out of control"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["1 km radius", "2 km radius", "5 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "How many people are affected or in danger?",
            "options": []
        },
        {
            "id": "trapped_people",
            "question": "Are people trapped in buildings or the fire zone?",
            "options": ["Yes, people trapped", "Evacuated safely", "None trapped"]
        },
        {
            "id": "evacuation_required",
            "question": "Is immediate evacuation required?",
            "options": ["Yes, urgent evacuation", "Precautionary evacuation", "No"]
        },
        {
            "id": "road_hazards",
            "question": "Are surrounding roads accessible or blocked by smoke and fire?",
            "options": ["Blocked by fire/smoke", "Poor visibility only", "Roads are clear"]
        },
        {
            "id": "injured_population",
            "question": "Are there burn casualties or smoke inhalation injuries?",
            "options": []
        },
        {
            "id": "immediate_assistance",
            "question": "What firefighting and rescue resources are needed?",
            "options": ["Fire engines", "Water tankers", "Ambulances", "Medical kits", "Evacuation transport"]
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the response team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ],
    "Urban Fire": [
        {
            "id": "severity",
            "question": "What is the fire severity and spread status?",
            "options": ["Contained to one structure", "Spreading to adjacent buildings", "Critical / High-rise involved"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["500 m radius", "1 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "How many people are affected or at risk?",
            "options": []
        },
        {
            "id": "trapped_people",
            "question": "Are people trapped inside buildings?",
            "options": ["Yes, people trapped inside", "Everyone evacuated", "Unknown"]
        },
        {
            "id": "evacuation_required",
            "question": "Is immediate evacuation required?",
            "options": ["Yes", "No"]
        },
        {
            "id": "road_hazards",
            "question": "Are access streets blocked by debris, fire, or parked vehicles?",
            "options": ["Streets blocked", "Narrow access only", "Clear access"]
        },
        {
            "id": "injured_population",
            "question": "How many casualties or injured persons are reported?",
            "options": []
        },
        {
            "id": "immediate_assistance",
            "question": "What emergency resources are needed?",
            "options": ["Fire tenders", "Ambulances", "Search & Rescue", "Burn trauma kits"]
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the response team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ],
    "Tsunami": [
        {
            "id": "severity",
            "question": "What is the water inundation level and severity?",
            "options": ["Moderate", "High", "Catastrophic"]
        },
        {
            "id": "affected_area",
            "question": "How far inland is the affected coastal area?",
            "options": ["500 m inland", "1 km inland", "2 km inland", "5 km inland"]
        },
        {
            "id": "affected_population",
            "question": "Estimated population affected along the coast?",
            "options": []
        },
        {
            "id": "stranded_population",
            "question": "How many people are stranded or displaced?",
            "options": []
        },
        {
            "id": "evacuation_required",
            "question": "Is urgent evacuation to higher ground required?",
            "options": ["Yes, immediate evacuation", "Evacuation underway", "No"]
        },
        {
            "id": "road_hazards",
            "question": "Are coastal roads washed out or impassable?",
            "options": ["Roads completely washed out", "Debris on roads", "Passable"]
        },
        {
            "id": "injured_population",
            "question": "Are there casualties or medical emergencies?",
            "options": []
        },
        {
            "id": "immediate_assistance",
            "question": "What emergency relief is required?",
            "options": ["Rescue boats", "Food", "Drinking water", "Emergency medical kits", "Shelters"]
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the relief team start from?",
            "options": ["Central Logistics Depot", "High Ground Assembly Hub", "Use Current GPS"]
        }
    ],
    "Heavy Rain / Storm": [
        {
            "id": "severity",
            "question": "How severe is the rain / storm impact?",
            "options": ["Low", "Moderate", "High", "Critical"]
        },
        {
            "id": "affected_area",
            "question": "Approximately how large is the affected area?",
            "options": ["1 km radius", "2 km radius", "5 km radius", "Draw Area on Map"]
        },
        {
            "id": "affected_population",
            "question": "How many people are affected?",
            "options": []
        },
        {
            "id": "road_hazards",
            "question": "Is there severe waterlogging, flooded roads, or fallen trees?",
            "options": ["Severe waterlogging", "Fallen trees blocking roads", "Passable with caution"]
        },
        {
            "id": "infrastructure_damage",
            "question": "Are there power outages or structural damage?",
            "options": ["Power outage widespread", "Minor damage", "No structural damage"]
        },
        {
            "id": "evacuation_required",
            "question": "Is evacuation required?",
            "options": ["Yes", "No"]
        },
        {
            "id": "medical_assistance",
            "question": "Is medical assistance needed?",
            "options": ["Yes, urgent medical help", "Minor injuries", "None"]
        },
        {
            "id": "immediate_assistance",
            "question": "What supplies are needed?",
            "options": ["Food", "Drinking water", "Emergency shelter", "Power backup"]
        },
        {
            "id": "volunteer_origin",
            "question": "Where will the response team start from?",
            "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
        }
    ]
}

# Generic fallback flow for Other / Tornado / Chemical / Heat / Cold / Collapse
DEFAULT_FLOW = [
    {
        "id": "severity",
        "question": "How severe is the incident impact?",
        "options": ["Low", "Moderate", "High", "Critical"]
    },
    {
        "id": "affected_area",
        "question": "Approximately how large is the affected area?",
        "options": ["500 m radius", "1 km radius", "2 km radius", "5 km radius", "Draw Area on Map"]
    },
    {
        "id": "affected_population",
        "question": "Approximately how many people are affected?",
        "options": []
    },
    {
        "id": "trapped_people",
        "question": "Are people trapped, stranded, or in immediate danger?",
        "options": ["Yes, trapped / in danger", "None reported"]
    },
    {
        "id": "injured_population",
        "question": "How many injured people are reported?",
        "options": []
    },
    {
        "id": "road_hazards",
        "question": "Are roads or access corridors blocked?",
        "options": ["Yes, roads blocked", "Passable"]
    },
    {
        "id": "evacuation_required",
        "question": "Is evacuation required?",
        "options": ["Yes", "No"]
    },
    {
        "id": "immediate_assistance",
        "question": "What emergency support is needed immediately?",
        "options": ["Food", "Drinking water", "Shelter", "Medical", "Evacuation"],
        "multi_select": True
    },
    {
        "id": "volunteer_origin",
        "question": "Where will the response team start from?",
        "options": ["Central Logistics Depot", "Use Current GPS", "Enter Location"]
    }
]

class DisasterQuestionEngine:
    """
    Dynamic Disaster-Specific Question Engine.
    Conversational pattern: One question at a time.
    1. Mandatory Initial Questions:
       Q1: District
       Q2: Town / City / Area
       Q3: Disaster Type
    2. Disaster-Specific Dynamic Flow:
       Selects questions according to the identified disaster type and tracks answers.
    """

    @classmethod
    def classify_disaster_type(cls, text: str) -> Optional[str]:
        cleaned = text.lower().strip()
        # Direct match with options
        for opt in DISASTER_OPTIONS:
            if opt["type"].lower() in cleaned:
                return opt["type"]

        if any(w in cleaned for w in ["flood", "flooding", "waterlogged", "submerged", "வெள்ளம்", "vellam", "muzhugiduchu"]):
            return "Flood"
        if any(w in cleaned for w in ["earthquake", "quake", "tremor", "நிலநடுக்கம்"]):
            return "Earthquake"
        if any(w in cleaned for w in ["cyclone", "storm", "hurricane", "typhoon", "புயல்", "puyal"]):
            return "Cyclone"
        if any(w in cleaned for w in ["landslide", "mudslide", "rockslide", "மண் சரிவு"]):
            return "Landslide"
        if any(w in cleaned for w in ["forest fire", "wildfire", "kaattu thee"]):
            return "Forest Fire"
        if any(w in cleaned for w in ["fire", "blaze", "thee", "urban fire"]):
            return "Urban Fire"
        if any(w in cleaned for w in ["tsunami", "sea surge"]):
            return "Tsunami"
        if any(w in cleaned for w in ["heavy rain", "rain", "storm", "cloudburst", "mazhai"]):
            return "Heavy Rain / Storm"
        if any(w in cleaned for w in ["tornado", "twister"]):
            return "Tornado"
        if any(w in cleaned for w in ["heat wave", "extreme heat"]):
            return "Extreme Heat"
        if any(w in cleaned for w in ["cold wave", "extreme cold"]):
            return "Extreme Cold"
        if any(w in cleaned for w in ["chemical", "gas leak", "industrial", "toxic"]):
            return "Industrial / Chemical Accident"
        if any(w in cleaned for w in ["building collapse", "collapsed building", "structure collapse"]):
            return "Building Collapse"
        if any(w in cleaned for w in ["emergency", "accident"]):
            return "Other Emergency"

        return None

    @classmethod
    def get_initial_question(cls) -> Dict[str, Any]:
        """The mandatory first question for every new incident."""
        return {
            "step_id": "district",
            "question": "Which district did the disaster happen in?",
            "options": []
        }
    @classmethod
    def is_step_multi_select(cls, disaster_type: str, step_id: Optional[str], options: Optional[List[str]] = None) -> bool:
        """Determines if a given step requires multi-select UI."""
        if step_id in ["immediate_assistance", "emergency_support"]:
            return True
        if options:
            opts_lower = [str(o).lower().strip() for o in options]
            emergency_keywords = ["food", "drinking water", "shelter", "medical", "evacuation"]
            matched = [k for k in emergency_keywords if k in opts_lower]
            if len(matched) >= 2:
                return True
        flow = DISASTER_FLOWS.get(disaster_type, DEFAULT_FLOW)
        for q in flow:
            if q["id"] == step_id:
                return bool(q.get("multi_select", False))
        return False

    @classmethod
    def determine_next_question(
        cls,
        answers: Dict[str, Any]
    ) -> Tuple[Optional[str], Optional[str], List[str], bool]:
        """
        Determines the next question to ask based on information already collected.
        Returns: (step_id, question_text, options_list, is_complete)
        """
        # Step 1: District
        if not answers.get("district"):
            return "district", "Which district did the disaster happen in?", [], False

        # Step 2: Town / City / Area
        if not answers.get("town"):
            return "town", "Which town, city, or area is affected?", [], False

        # Step 3: Disaster Type
        if not answers.get("disaster_type"):
            opts = [o["label"] for o in DISASTER_OPTIONS]
            return "disaster_type", "What type of disaster happened?", opts, False

        # Steps 4+: Disaster-Specific Flow
        dtype = answers.get("disaster_type", "Flood")
        flow = DISASTER_FLOWS.get(dtype, DEFAULT_FLOW)

        for q in flow:
            qid = q["id"]
            if answers.get(qid) is None or str(answers.get(qid)).strip() == "":
                return qid, q["question"], q["options"], False

        # All questions answered!
        return None, "All critical incident information collected. I have prepared the emergency relief plan. Please review the details below before confirmation.", [], True

    @classmethod
    def extract_answers_from_text(
        cls,
        current_step: Optional[str],
        user_text: str,
        answers: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Parses user text to update the current step and extract any additional parameters.
        Does not ask again if already provided.
        """
        text = user_text.strip()
        lower = text.lower()
        res = answers.copy()

        # If current step is district
        if current_step == "district":
            # Clean district name
            clean = re.sub(r'\b(?:district|dt|la|in|area)\b', '', text, flags=re.IGNORECASE).strip()
            res["district"] = clean or text

        # If current step is town
        elif current_step == "town":
            clean = re.sub(r'\b(?:town|city|area|la|in)\b', '', text, flags=re.IGNORECASE).strip()
            res["town"] = clean or text

        # If current step is disaster_type
        elif current_step == "disaster_type":
            dtype = cls.classify_disaster_type(text)
            res["disaster_type"] = dtype or text

        # If current step is severity
        elif current_step == "severity":
            if any(w in lower for w in ["critical", "catastrophic", "extreme", "out of control", "udane"]):
                res["severity"] = "CRITICAL"
            elif any(w in lower for w in ["high", "heavy", "severe", "spreading rapidly"]):
                res["severity"] = "HIGH"
            elif any(w in lower for w in ["moderate", "medium"]):
                res["severity"] = "MEDIUM"
            elif any(w in lower for w in ["low", "minor", "contained"]):
                res["severity"] = "LOW"
            else:
                res["severity"] = text.upper()

        # If current step is affected_area
        elif current_step == "affected_area":
            m_num = re.search(r'(\d+(?:\.\d+)?)\s*(?:km|k\.m\.|m|meter|kilomet|radius)', lower)
            if "500" in lower and ("m" in lower or "meter" in lower):
                res["affected_area_km2"] = 0.79
                res["affected_area"] = "500 m radius"
            elif "1" in lower and "km" in lower:
                res["affected_area_km2"] = 3.14
                res["affected_area"] = "1 km radius"
            elif "2" in lower and "km" in lower:
                res["affected_area_km2"] = 12.57
                res["affected_area"] = "2 km radius"
            elif "5" in lower and "km" in lower:
                res["affected_area_km2"] = 78.54
                res["affected_area"] = "5 km radius"
            elif m_num:
                val = float(m_num.group(1))
                if "m" in lower and "km" not in lower:
                    val = val / 1000.0
                res["affected_area_km2"] = round(3.14159 * (val ** 2), 2)
                res["affected_area"] = f"{val} km radius"
            else:
                res["affected_area"] = text
                res["affected_area_km2"] = 1.0

        # If current step is affected_population
        elif current_step == "affected_population":
            m = re.search(r'(\d+[\d,]*)', text)
            if m:
                num = int(m.group(1).replace(",", ""))
                res["affected_population"] = num
                res["reported_population"] = num
            else:
                res["affected_population"] = text

        # If current step is stranded_population
        elif current_step == "stranded_population":
            m = re.search(r'(\d+[\d,]*)', text)
            if m:
                res["stranded_population"] = int(m.group(1).replace(",", ""))
            else:
                res["stranded_population"] = 0

        # If current step is injured_population
        elif current_step == "injured_population":
            m = re.search(r'(\d+[\d,]*)', text)
            if m:
                res["injured_population"] = int(m.group(1).replace(",", ""))
            else:
                res["injured_population"] = 0

        # If current step is evacuation_required
        elif current_step == "evacuation_required":
            if any(w in lower for w in ["yes", "required", "need", "urgent", "underway", "aam", "venum"]):
                res["evacuation_required"] = True
            elif any(w in lower for w in ["no", "illa", "not needed"]):
                res["evacuation_required"] = False
            else:
                res["evacuation_required"] = True

        # If current step is road_hazards
        elif current_step == "road_hazards":
            res["road_hazards"] = text

        # If current step is volunteer_origin
        elif current_step == "volunteer_origin":
            res["volunteer_origin"] = text

        # If current step is immediate_assistance or emergency_support
        elif current_step in ["immediate_assistance", "emergency_support"]:
            res["immediate_assistance"] = text
            mapped = []
            for label, key in [
                ("food", "food"),
                ("drinking water", "drinking_water"),
                ("water", "drinking_water"),
                ("shelter", "shelter"),
                ("medical", "medical"),
                ("evacuation", "evacuation"),
                ("rescue", "rescue"),
                ("boat", "boats"),
            ]:
                if label in lower:
                    if key not in mapped:
                        mapped.append(key)
            if mapped:
                res["emergency_support"] = mapped
            else:
                res["emergency_support"] = [t.strip().lower().replace(" ", "_") for t in text.split(",") if t.strip()]

        else:
            # Generic step
            if current_step:
                res[current_step] = text

        # Also opportunistic extraction: check if user provided other information in the same message!
        # E.g. user said "Around 3000 people affected and 500 stranded"
        m_aff = re.search(r'(\d+[\d,]*)\s*(?:people|makkal)?\s*affected', lower)
        if m_aff and "affected_population" not in res:
            res["affected_population"] = int(m_aff.group(1).replace(",", ""))
            res["reported_population"] = res["affected_population"]

        m_str = re.search(r'(\d+[\d,]*)\s*(?:people|makkal)?\s*(?:stranded|trapped)', lower)
        if m_str and "stranded_population" not in res:
            res["stranded_population"] = int(m_str.group(1).replace(",", ""))

        if ("evacuation is required" in lower or "need evacuation" in lower) and "evacuation_required" not in res:
            res["evacuation_required"] = True

        return res

    @classmethod
    def compute_progress(cls, answers: Dict[str, Any]) -> Dict[str, Any]:
        """Calculates stage completion for UI progress indicator."""
        has_district = bool(answers.get("district"))
        has_town = bool(answers.get("town"))
        has_disaster = bool(answers.get("disaster_type"))
        has_location = bool(answers.get("latitude") and answers.get("longitude"))
        has_impact = bool(answers.get("affected_area_km2") or answers.get("affected_population") or answers.get("reported_population"))
        has_hazards = bool(answers.get("road_hazards") or answers.get("hazards"))
        has_resources = bool(answers.get("resource_requirements"))
        has_mission = bool(answers.get("mission"))
        has_routing = bool(answers.get("volunteer_origin"))

        return {
            "district": has_district,
            "town": has_town,
            "disaster": has_disaster,
            "location": has_location,
            "impact": has_impact,
            "hazards": has_hazards,
            "resources": has_resources,
            "mission": has_mission,
            "routing": has_routing
        }
