import re
import urllib.parse
from typing import Dict, Any, Optional, List, Tuple
import requests

# Pre-compiled regex patterns for coordinate extraction
COORD_PATTERN = re.compile(
    r'([-+]?\d{1,2}(?:\.\d+)?)\s*[,;\s]\s*([-+]?\d{1,3}(?:\.\d+)?)'
)
LABELED_COORD_PATTERN = re.compile(
    r'(?:lat|latitude)[:=\s]+([-+]?\d{1,2}(?:\.\d+)?)\s*[,;\s]+\s*(?:lon|lng|longitude)[:=\s]+([-+]?\d{1,3}(?:\.\d+)?)',
    re.IGNORECASE
)

# Ambiguous location names that require clarification when provided without city context
AMBIGUOUS_NAMES: Dict[str, List[str]] = {
    "anna nagar": [
        "Anna Nagar, Chennai",
        "Anna Nagar, Madurai",
        "Anna Nagar, Coimbatore",
        "Anna Nagar, Tiruchirappalli"
    ],
    "gandhi nagar": [
        "Gandhi Nagar, Chennai",
        "Gandhi Nagar, Coimbatore",
        "Gandhi Nagar, Vellore",
        "Gandhi Nagar, Tiruppur"
    ],
    "kamaraj nagar": [
        "Kamaraj Nagar, Madurai",
        "Kamaraj Nagar, Chennai",
        "Kamaraj Nagar, Salem"
    ],
    "main road": [
        "Please provide the specific city or district"
    ],
    "bus stand": [
        "Please specify which town or city's bus stand"
    ],
    "market": [
        "Please specify the city or locality of the market"
    ]
}

# Reliable regional geographic coordinates catalog for instant, deterministic resolution
REGIONAL_CATALOG: Dict[str, Dict[str, Any]] = {
    "mettupalayam": {
        "location_name": "Mettupalayam",
        "formatted_address": "Mettupalayam, Coimbatore District, Tamil Nadu, India",
        "latitude": 11.3000,
        "longitude": 76.9400,
        "confidence": 0.95
    },
    "mettupalayam coimbatore": {
        "location_name": "Mettupalayam, Coimbatore",
        "formatted_address": "Mettupalayam, Coimbatore District, Tamil Nadu, India",
        "latitude": 11.3000,
        "longitude": 76.9400,
        "confidence": 0.98
    },
    "mettupalayam bus stand": {
        "location_name": "Mettupalayam Bus Stand",
        "formatted_address": "Mettupalayam Bus Terminus, Coimbatore Road, Mettupalayam, Tamil Nadu, India",
        "latitude": 11.3025,
        "longitude": 76.9421,
        "confidence": 0.96
    },
    "coimbatore": {
        "location_name": "Coimbatore",
        "formatted_address": "Coimbatore, Tamil Nadu, India",
        "latitude": 11.0168,
        "longitude": 76.9558,
        "confidence": 0.95
    },
    "pollachi": {
        "location_name": "Pollachi",
        "formatted_address": "Pollachi, Coimbatore District, Tamil Nadu, India",
        "latitude": 10.6609,
        "longitude": 77.0048,
        "confidence": 0.95
    },
    "singanallur": {
        "location_name": "Singanallur, Coimbatore",
        "formatted_address": "Singanallur, Coimbatore, Tamil Nadu, India",
        "latitude": 11.0016,
        "longitude": 77.0266,
        "confidence": 0.94
    },
    "gandhipuram": {
        "location_name": "Gandhipuram, Coimbatore",
        "formatted_address": "Gandhipuram, Coimbatore, Tamil Nadu, India",
        "latitude": 11.0183,
        "longitude": 76.9644,
        "confidence": 0.95
    },
    "peelamedu": {
        "location_name": "Peelamedu, Coimbatore",
        "formatted_address": "Peelamedu, Coimbatore, Tamil Nadu, India",
        "latitude": 11.0280,
        "longitude": 77.0040,
        "confidence": 0.94
    },
    "chennai": {
        "location_name": "Chennai",
        "formatted_address": "Chennai, Tamil Nadu, India",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "confidence": 0.96
    },
    "anna nagar chennai": {
        "location_name": "Anna Nagar, Chennai",
        "formatted_address": "Anna Nagar, Chennai, Tamil Nadu, India",
        "latitude": 13.0850,
        "longitude": 80.2101,
        "confidence": 0.97
    },
    "anna nagar coimbatore": {
        "location_name": "Anna Nagar, Coimbatore",
        "formatted_address": "Anna Nagar, Coimbatore, Tamil Nadu, India",
        "latitude": 11.0205,
        "longitude": 76.9480,
        "confidence": 0.95
    },
    "madurai": {
        "location_name": "Madurai",
        "formatted_address": "Madurai, Tamil Nadu, India",
        "latitude": 9.9252,
        "longitude": 78.1198,
        "confidence": 0.95
    },
    "salem": {
        "location_name": "Salem",
        "formatted_address": "Salem, Tamil Nadu, India",
        "latitude": 11.6643,
        "longitude": 78.1460,
        "confidence": 0.95
    },
    "tiruppur": {
        "location_name": "Tiruppur",
        "formatted_address": "Tiruppur, Tamil Nadu, India",
        "latitude": 11.1085,
        "longitude": 77.3411,
        "confidence": 0.95
    },
    "ooty": {
        "location_name": "Udhagamandalam (Ooty)",
        "formatted_address": "Udhagamandalam, Nilgiris District, Tamil Nadu, India",
        "latitude": 11.4102,
        "longitude": 76.6950,
        "confidence": 0.95
    }
}

class GeocodingService:
    """
    Geocoding abstraction providing:
    1. Direct GPS coordinate extraction
    2. Ambiguous location detection with clarification prompt
    3. Deterministic regional catalog matching
    4. OpenStreetMap Nominatim fallback with timeout & caching
    """

    _cache: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def extract_direct_coordinates(cls, text: str) -> Optional[Tuple[float, float]]:
        # Check labeled format: lat: X, lng: Y
        m_labeled = LABELED_COORD_PATTERN.search(text)
        if m_labeled:
            try:
                lat = float(m_labeled.group(1))
                lng = float(m_labeled.group(2))
                if -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0:
                    return lat, lng
            except ValueError:
                pass

        # Check raw coordinate format: 11.0168, 76.9558
        m_coord = COORD_PATTERN.search(text)
        if m_coord:
            try:
                lat = float(m_coord.group(1))
                lng = float(m_coord.group(2))
                # Validate reasonable latitude/longitude
                if -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0:
                    return lat, lng
            except ValueError:
                pass

        return None

    @classmethod
    def check_ambiguity(cls, query: str) -> Optional[Dict[str, Any]]:
        cleaned = query.strip().lower()
        cleaned_no_punct = re.sub(r'[^\w\s]', '', cleaned).strip()

        # If user explicitly provided city context alongside the ambiguous name, it's not ambiguous
        cities = ["coimbatore", "chennai", "madurai", "salem", "trichy", "tiruchirappalli", "tiruppur", "vellore", "bangalore"]
        has_city = any(c in cleaned for c in cities)

        if not has_city:
            for amb_key, suggestions in AMBIGUOUS_NAMES.items():
                if cleaned_no_punct == amb_key or cleaned_no_punct.startswith(amb_key):
                    return {
                        "is_ambiguous": True,
                        "ambiguity_message": f"Which {query.title()} do you mean? Please provide the city or share the map location.",
                        "suggestions": suggestions,
                        "location_name": query.strip(),
                        "formatted_address": "",
                        "latitude": None,
                        "longitude": None,
                        "confidence": 0.3
                    }
        return None

    @classmethod
    def resolve_location(cls, query: str) -> Dict[str, Any]:
        """
        Main geocoding method.
        Never hardcodes fixed location for all queries; resolves dynamically.
        """
        if not query or not query.strip():
            return {
                "location_name": "",
                "formatted_address": "",
                "latitude": None,
                "longitude": None,
                "confidence": 0.0,
                "is_ambiguous": False,
                "ambiguity_message": "No location text provided.",
                "suggestions": []
            }

        query_str = query.strip()

        # 1. Direct coordinates
        direct_coords = cls.extract_direct_coordinates(query_str)
        if direct_coords:
            lat, lng = direct_coords
            return {
                "location_name": f"Coordinates ({lat:.4f}, {lng:.4f})",
                "formatted_address": f"GPS Location [{lat:.5f}, {lng:.5f}]",
                "latitude": lat,
                "longitude": lng,
                "confidence": 1.0,
                "is_ambiguous": False,
                "ambiguity_message": None,
                "suggestions": []
            }

        # 2. Ambiguity check
        ambiguity = cls.check_ambiguity(query_str)
        if ambiguity:
            return ambiguity

        # 3. Check memory cache
        cache_key = query_str.lower()
        if cache_key in cls._cache:
            return cls._cache[cache_key]

        # 4. Regional catalog matching
        normalized = re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', ' ', cache_key)).strip()
        # Direct match or partial match in catalog
        for cat_key, cat_data in REGIONAL_CATALOG.items():
            if cat_key == normalized or cat_key in normalized or normalized in cat_key:
                res = {
                    "location_name": cat_data["location_name"],
                    "formatted_address": cat_data["formatted_address"],
                    "latitude": cat_data["latitude"],
                    "longitude": cat_data["longitude"],
                    "confidence": cat_data["confidence"],
                    "is_ambiguous": False,
                    "ambiguity_message": None,
                    "suggestions": []
                }
                cls._cache[cache_key] = res
                return res

        # 5. External Geocoder (OSM Nominatim, then Photon fallback) with fast timeout
        try:
            url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(query_str)}&format=json&limit=1"
            headers = {"User-Agent": "DisasterReliefAutonomousRouting/1.0 (emergency-coord)"}
            resp = requests.get(url, headers=headers, timeout=4.0)
            if resp.status_code == 200:
                data = resp.json()
                if data and len(data) > 0:
                    first = data[0]
                    lat = float(first["lat"])
                    lon = float(first["lon"])
                    display_name = first.get("display_name", query_str)
                    res = {
                        "location_name": query_str.title(),
                        "formatted_address": display_name,
                        "latitude": lat,
                        "longitude": lon,
                        "confidence": 0.88,
                        "is_ambiguous": False,
                        "ambiguity_message": None,
                        "suggestions": []
                    }
                    cls._cache[cache_key] = res
                    return res
        except Exception:
            pass

        try:
            p_url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(query_str)}&limit=1"
            headers = {"User-Agent": "DisasterReliefAutonomousRouting/1.0 (emergency-coord)"}
            resp = requests.get(p_url, headers=headers, timeout=4.0)
            if resp.status_code == 200:
                feats = resp.json().get("features", [])
                if feats:
                    coords = feats[0].get("geometry", {}).get("coordinates", [])
                    props = feats[0].get("properties", {})
                    if len(coords) >= 2:
                        lon, lat = float(coords[0]), float(coords[1])
                        parts = [p for p in [props.get("name"), props.get("city") or props.get("county"), props.get("state"), props.get("country")] if p]
                        display_name = ", ".join(parts) or query_str
                        res = {
                            "location_name": props.get("name") or query_str.title(),
                            "formatted_address": display_name,
                            "latitude": lat,
                            "longitude": lon,
                            "confidence": 0.85,
                            "is_ambiguous": False,
                            "ambiguity_message": None,
                            "suggestions": []
                        }
                        cls._cache[cache_key] = res
                        return res
        except Exception:
            pass

        # 6. Fallback if unresolvable
        return {
            "location_name": query_str,
            "formatted_address": "",
            "latitude": None,
            "longitude": None,
            "confidence": 0.2,
            "is_ambiguous": True,
            "ambiguity_message": f"Could not confirm location for '{query_str}'. Please confirm on the map or provide city.",
            "suggestions": []
        }

    @classmethod
    def resolve_entity_coordinates(
        cls,
        db: Any,
        location_text: Optional[str],
        lat: Optional[float],
        lng: Optional[float],
        default_labels: Optional[List[str]] = None
    ) -> Tuple[float, float]:
        """Resolves real coordinates for an entity when location text is supplied with default placeholder coords."""
        from backend.app.models.models import RegionState
        is_placeholder = lat is None or lng is None or (abs(lat - 11.0168) < 1e-4 and abs(lng - 76.9558) < 1e-4)
        defaults = {s.lower() for s in (default_labels or [])}
        loc = (location_text or "").strip()
        if is_placeholder and loc and loc.lower() not in defaults:
            geo = cls.resolve_location(loc)
            if geo.get("latitude") is not None and geo.get("longitude") is not None:
                return float(geo["latitude"]), float(geo["longitude"])
        if is_placeholder:
            region = db.query(RegionState).filter(RegionState.id == "active").first()
            if region:
                return float(region.latitude), float(region.longitude)
        return float(lat or 11.0168), float(lng or 76.9558)
