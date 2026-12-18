import json
import math
import uuid
import datetime
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional, Tuple
import networkx as nx
import requests
from sqlalchemy.orm import Session

from backend.app.models.models import (
    DisasterEvent,
    RoadSegment,
    HazardEvent,
    Vehicle,
    Volunteer,
    Supply,
    Mission,
    RoutePlan,
    AlertItem,
    AuditRecord,
    SyncEvent,
    IncidentDraft,
    RegionState,
)
from backend.app.routing.graph import haversine_distance_km
from backend.app.routing.engine import RoutingEngine
from backend.app.services.geocoding_service import GeocodingService
from backend.app.services.population_engine import PopulationEstimationEngine

HTTP_HEADERS = {"User-Agent": "DisasterReliefAutonomousRouting/1.0 (emergency-ops)"}


class LiveDataService:
    """
    Live geospatial and operational data integration service:
    - OpenStreetMap road network extraction via OSRM real street steps & geometries
    - Real local hospitals, transit hubs, and staging depots via Photon / Nominatim
    - Live global disaster feeds via USGS Earthquakes & GDACS Alerts
    - Real-time weather and river flood discharge telemetry via Open-Meteo
    """

    @classmethod
    def get_or_create_region_state(cls, db: Session) -> RegionState:
        state = db.query(RegionState).filter(RegionState.id == "active").first()
        if not state:
            state = RegionState(
                id="active",
                city_name="Coimbatore, Tamil Nadu, India",
                latitude=11.0168,
                longitude=76.9558,
                weather_json="{}",
            )
            db.add(state)
            db.commit()
            db.refresh(state)
        return state

    @classmethod
    def _discover_city_facilities(cls, city_name: str, center_lat: float, center_lng: float) -> List[Dict[str, Any]]:
        """Finds real local hospitals, fire stations, and transit hubs around the city via Photon."""
        facilities: List[Dict[str, Any]] = []
        queries = [
            ("hospital", "Medical Depot"),
            ("railway station", "Central Logistics Hub"),
            ("bus stand", "Regional Transit Staging"),
            ("fire station", "Emergency Response Station"),
        ]

        def _fetch(q_term: str, role: str):
            found = []
            try:
                url = (
                    f"https://photon.komoot.io/api/?q={urllib.parse.quote(q_term)}"
                    f"&lat={center_lat}&lon={center_lng}&limit=5"
                )
                r = requests.get(url, headers=HTTP_HEADERS, timeout=6.0)
                if r.status_code == 200:
                    for feat in r.json().get("features", []):
                        coords = feat.get("geometry", {}).get("coordinates", [])
                        props = feat.get("properties", {})
                        if len(coords) < 2:
                            continue
                        lon, lat = float(coords[0]), float(coords[1])
                        dist = haversine_distance_km(center_lat, center_lng, lat, lon)
                        name = props.get("name") or props.get("street") or ""
                        osm_val = str(props.get("osm_value") or "").lower()
                        skip_vals = {"parking", "garden", "residential", "unclassified", "tertiary", "secondary", "primary", "road", "service"}
                        if (
                            0.2 <= dist <= 12.0
                            and name
                            and osm_val not in skip_vals
                            and not any(w in name.lower() for w in ["parking", "garden", "opposite"])
                            and name.lower() not in {"hospital", "hospital.", "station"}
                        ):
                            found.append({
                                "name": name,
                                "role": role,
                                "lat": round(lat, 6),
                                "lng": round(lon, 6),
                                "distance_km": round(dist, 2),
                            })
            except Exception:
                pass
            return found

        with ThreadPoolExecutor(max_workers=4) as pool:
            for res in pool.map(lambda item: _fetch(*item), queries):
                for fac in res:
                    if not any(haversine_distance_km(fac["lat"], fac["lng"], f["lat"], f["lng"]) < 0.8 for f in facilities):
                        facilities.append(fac)

        city_short = city_name.split(",")[0].strip() or "Regional"
        if not facilities:
            facilities = [
                {"name": f"{city_short} Central Logistics Depot", "role": "Central Logistics Hub", "lat": round(center_lat, 6), "lng": round(center_lng, 6), "distance_km": 0.0},
                {"name": f"{city_short} General Hospital Hub", "role": "Medical Depot", "lat": round(center_lat + 0.018, 6), "lng": round(center_lng + 0.015, 6), "distance_km": 2.6},
                {"name": f"{city_short} Northern Staging Station", "role": "Emergency Response Station", "lat": round(center_lat - 0.016, 6), "lng": round(center_lng + 0.02, 6), "distance_km": 2.8},
            ]
        return facilities[:6]

    @classmethod
    def _compass_anchors(cls, lat: float, lng: float, radius_km: float = 3.8) -> List[Tuple[str, float, float]]:
        lat_deg = radius_km / 111.0
        lng_deg = radius_km / max(10.0, 111.0 * math.cos(math.radians(lat)))
        anchors = []
        for idx, deg in enumerate([0, 60, 120, 180, 240, 300]):
            rad = math.radians(deg)
            anchors.append((
                f"HUB-{idx+1}",
                round(lat + lat_deg * math.cos(rad), 6),
                round(lng + lng_deg * math.sin(rad), 6),
            ))
        return anchors

    @classmethod
    def _fetch_osrm_corridor(cls, p1: Tuple[float, float], p2: Tuple[float, float]) -> List[Dict[str, Any]]:
        """Queries OSRM for real street corridors (including alternatives) between two coordinates."""
        url = (
            f"https://router.project-osrm.org/route/v1/driving/"
            f"{p1[1]},{p1[0]};{p2[1]},{p2[0]}"
            f"?alternatives=true&steps=true&geometries=geojson&overview=full"
        )
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=8.0)
            if r.status_code == 200:
                data = r.json()
                return data.get("routes", [])
        except Exception:
            pass
        return []

    @classmethod
    def _build_osm_road_segments(cls, city_name: str, center_lat: float, center_lng: float) -> Tuple[List[RoadSegment], Dict[str, Tuple[float, float]]]:
        """
        Builds a connected real-street RoadSegment graph G=(V,E) using OSRM routes
        between ring anchors and city center, preserving curved street geometries.
        """
        city_short = city_name.split(",")[0].strip() or "City"
        anchors = cls._compass_anchors(center_lat, center_lng, radius_km=3.8)
        hubs = [(center_lat, center_lng)] + [(a[1], a[2]) for a in anchors]

        # Build ring + radial spokes + cross corridors for multi-path redundancy
        pairs = [
            (hubs[1], hubs[2]), (hubs[2], hubs[3]), (hubs[3], hubs[4]),
            (hubs[4], hubs[5]), (hubs[5], hubs[6]), (hubs[6], hubs[1]),
            (hubs[0], hubs[1]), (hubs[0], hubs[3]), (hubs[0], hubs[5]),
            (hubs[2], hubs[5]), (hubs[4], hubs[1]),
        ]

        routes_pool: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(cls._fetch_osrm_corridor, p1, p2) for p1, p2 in pairs]
            for fut in as_completed(futures):
                routes_pool.extend(fut.result()[:2])

        # Node clustering (~180m snap tolerance so shared street intersections merge cleanly)
        nodes: List[Tuple[str, float, float]] = []

        def snap_node(pt_lat: float, pt_lng: float) -> Tuple[str, float, float]:
            for nid, nlat, nlng in nodes:
                if haversine_distance_km(pt_lat, pt_lng, nlat, nlng) <= 0.18:
                    return nid, nlat, nlng
            nid = f"JCT-{len(nodes)+1:03d}"
            nodes.append((nid, round(pt_lat, 6), round(pt_lng, 6)))
            return nid, round(pt_lat, 6), round(pt_lng, 6)

        built_segments: List[RoadSegment] = []
        edge_keys = set()
        seg_counter = 1

        for rt in routes_pool:
            for leg in rt.get("legs", []):
                steps = leg.get("steps", [])
                acc_coords: List[List[float]] = []
                acc_dist_m = 0.0
                acc_dur_s = 0.0
                acc_names: List[str] = []

                def flush_segment():
                    nonlocal seg_counter, acc_coords, acc_dist_m, acc_dur_s, acc_names
                    if len(acc_coords) < 2:
                        acc_coords = []
                        acc_dist_m = 0.0
                        acc_dur_s = 0.0
                        acc_names = []
                        return
                    s_pt = acc_coords[0]
                    e_pt = acc_coords[-1]
                    u_id, u_lat, u_lng = snap_node(s_pt[0], s_pt[1])
                    v_id, v_lat, v_lng = snap_node(e_pt[0], e_pt[1])
                    if u_id != v_id:
                        pair_key = tuple(sorted([u_id, v_id]))
                        if pair_key not in edge_keys:
                            edge_keys.add(pair_key)
                            dist_km = max(0.25, round(acc_dist_m / 1000.0, 2))
                            eta_min = max(0.8, round(acc_dur_s / 60.0, 1))
                            chosen_name = next((n for n in acc_names if n), f"{city_short} Arterial {seg_counter}")
                            lower_name = chosen_name.lower()
                            rtype = (
                                "BRIDGE" if "bridge" in lower_name or "flyover" in lower_name
                                else "HIGHWAY" if "nh" in lower_name or "highway" in lower_name or "bypass" in lower_name
                                else "ARTERIAL"
                            )
                            risk = 0.18 if rtype == "BRIDGE" else (0.06 if rtype == "HIGHWAY" else 0.1)
                            # Downsample dense OSRM geometry slightly while preserving curves
                            geom = acc_coords if len(acc_coords) <= 24 else [acc_coords[0]] + acc_coords[1:-1:max(1, len(acc_coords)//20)] + [acc_coords[-1]]
                            built_segments.append(RoadSegment(
                                segment_id=f"OSM-{seg_counter:03d}",
                                name=chosen_name[:120],
                                start_node=u_id,
                                end_node=v_id,
                                start_lat=u_lat,
                                start_lng=u_lng,
                                end_lat=v_lat,
                                end_lng=v_lng,
                                distance_km=dist_km,
                                estimated_time_min=eta_min,
                                risk_score=round(risk, 2),
                                availability="OPEN",
                                road_type=rtype,
                                capacity_tonnes=25.0 if rtype == "HIGHWAY" else 18.0,
                                geometry=json.dumps(geom),
                            ))
                            seg_counter += 1
                    acc_coords = []
                    acc_dist_m = 0.0
                    acc_dur_s = 0.0
                    acc_names = []

                for step in steps:
                    raw_coords = step.get("geometry", {}).get("coordinates", [])
                    step_latlngs = [[round(c[1], 6), round(c[0], 6)] for c in raw_coords if len(c) >= 2]
                    if not step_latlngs:
                        continue
                    sname = (step.get("name") or step.get("ref") or "").strip()
                    if sname and sname not in acc_names:
                        acc_names.append(sname)
                    if not acc_coords:
                        acc_coords.extend(step_latlngs)
                    else:
                        acc_coords.extend(step_latlngs[1:] if step_latlngs[0] == acc_coords[-1] else step_latlngs)
                    acc_dist_m += float(step.get("distance", 0.0))
                    acc_dur_s += float(step.get("duration", 0.0))

                    # Flush segment at meaningful ~1.1km intersections
                    if acc_dist_m >= 1100.0:
                        flush_segment()
                        if len(built_segments) >= 65:
                            break
                flush_segment()
                if len(built_segments) >= 65:
                    break
            if len(built_segments) >= 65:
                break

        # Ensure full graph connectivity across all built segments
        if built_segments:
            g = nx.Graph()
            node_coords = {}
            for s in built_segments:
                node_coords[s.start_node] = (s.start_lat, s.start_lng)
                node_coords[s.end_node] = (s.end_lat, s.end_lng)
                g.add_edge(s.start_node, s.end_node)
            comps = sorted([list(c) for c in nx.connected_components(g)], key=len, reverse=True)
            if len(comps) > 1:
                main_nodes = comps[0]
                for other_comp in comps[1:]:
                    best_pair = None
                    best_d = float("inf")
                    for u in other_comp:
                        for v in main_nodes:
                            d = haversine_distance_km(
                                node_coords[u][0], node_coords[u][1],
                                node_coords[v][0], node_coords[v][1],
                            )
                            if d < best_d:
                                best_d = d
                                best_pair = (u, v)
                    if best_pair and tuple(sorted(best_pair)) not in edge_keys:
                        u, v = best_pair
                        edge_keys.add(tuple(sorted(best_pair)))
                        u_c, v_c = node_coords[u], node_coords[v]
                        built_segments.append(RoadSegment(
                            segment_id=f"OSM-{seg_counter:03d}",
                            name=f"{city_short} Link Corridor {seg_counter}",
                            start_node=u,
                            end_node=v,
                            start_lat=u_c[0],
                            start_lng=u_c[1],
                            end_lat=v_c[0],
                            end_lng=v_c[1],
                            distance_km=max(0.3, round(best_d, 2)),
                            estimated_time_min=max(1.0, round(best_d * 2.2, 1)),
                            risk_score=0.1,
                            availability="OPEN",
                            road_type="ARTERIAL",
                            capacity_tonnes=15.0,
                            geometry=json.dumps([[u_c[0], u_c[1]], [v_c[0], v_c[1]]]),
                        ))
                        seg_counter += 1
                        main_nodes.extend(other_comp)

        # Fallback guaranteed connected grid if OSRM was completely unreachable
        if not built_segments:
            pts = [
                ("JCT-001", center_lat, center_lng),
                ("JCT-002", round(center_lat + 0.015, 6), round(center_lng + 0.012, 6)),
                ("JCT-003", round(center_lat + 0.025, 6), round(center_lng - 0.008, 6)),
                ("JCT-004", round(center_lat - 0.012, 6), round(center_lng + 0.018, 6)),
                ("JCT-005", round(center_lat - 0.018, 6), round(center_lng - 0.014, 6)),
            ]
            fallback_links = [
                (0, 1, f"{city_short} Central Arterial"),
                (1, 2, f"{city_short} Northern Bypass"),
                (0, 3, f"{city_short} Eastern Ring Road"),
                (3, 1, f"{city_short} Hospital Link"),
                (0, 4, f"{city_short} Southern Corridor"),
                (4, 2, f"{city_short} Western Relief Highway"),
            ]
            for idx, (i, j, nm) in enumerate(fallback_links, 1):
                u_id, u_lat, u_lng = pts[i]
                v_id, v_lat, v_lng = pts[j]
                d_km = max(0.5, round(haversine_distance_km(u_lat, u_lng, v_lat, v_lng), 2))
                built_segments.append(RoadSegment(
                    segment_id=f"OSM-{idx:03d}",
                    name=nm,
                    start_node=u_id,
                    end_node=v_id,
                    start_lat=u_lat,
                    start_lng=u_lng,
                    end_lat=v_lat,
                    end_lng=v_lng,
                    distance_km=d_km,
                    estimated_time_min=round(d_km * 2.1, 1),
                    risk_score=0.1,
                    availability="OPEN",
                    road_type="ARTERIAL",
                    capacity_tonnes=18.0,
                    geometry=json.dumps([[u_lat, u_lng], [v_lat, v_lng]]),
                ))

        node_map = {}
        for s in built_segments:
            node_map[s.start_node] = (s.start_lat, s.start_lng)
            node_map[s.end_node] = (s.end_lat, s.end_lng)
        return built_segments, node_map

    @classmethod
    def fetch_live_weather_and_flood(cls, lat: float, lng: float) -> Dict[str, Any]:
        """Fetches real-time Open-Meteo weather & GloFAS river flood discharge telemetry."""
        telemetry: Dict[str, Any] = {
            "latitude": lat,
            "longitude": lng,
            "temperature_c": None,
            "humidity_pct": None,
            "precipitation_mm": 0.0,
            "wind_kmh": 0.0,
            "river_discharge_m3s": 0.0,
            "flood_risk_level": "LOW",
            "fetched_at": datetime.datetime.utcnow().isoformat() + "Z",
            "source": "Open-Meteo + GloFAS",
        }

        def _get_weather():
            try:
                u = (
                    f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}"
                    "&current=temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m,weather_code"
                )
                r = requests.get(u, headers=HTTP_HEADERS, timeout=6.0)
                if r.status_code == 200:
                    return r.json().get("current", {})
            except Exception:
                pass
            return {}

        def _get_flood():
            try:
                u = (
                    f"https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lng}"
                    "&daily=river_discharge,river_discharge_max&forecast_days=3"
                )
                r = requests.get(u, headers=HTTP_HEADERS, timeout=6.0)
                if r.status_code == 200:
                    return r.json().get("daily", {})
            except Exception:
                pass
            return {}

        with ThreadPoolExecutor(max_workers=2) as pool:
            w_fut = pool.submit(_get_weather)
            f_fut = pool.submit(_get_flood)
            cur = w_fut.result()
            daily = f_fut.result()

        if cur:
            telemetry["temperature_c"] = cur.get("temperature_2m")
            telemetry["humidity_pct"] = cur.get("relative_humidity_2m")
            telemetry["precipitation_mm"] = float(cur.get("precipitation") or cur.get("rain") or 0.0)
            telemetry["wind_kmh"] = float(cur.get("wind_speed_10m") or 0.0)

        discharges = [x for x in (daily.get("river_discharge") or []) if x is not None]
        if discharges:
            telemetry["river_discharge_m3s"] = round(float(max(discharges)), 2)

        precip = telemetry["precipitation_mm"]
        disch = telemetry["river_discharge_m3s"]
        if precip >= 20.0 or disch >= 500.0:
            telemetry["flood_risk_level"] = "CRITICAL"
        elif precip >= 8.0 or disch >= 180.0:
            telemetry["flood_risk_level"] = "HIGH"
        elif precip >= 2.0 or disch >= 60.0:
            telemetry["flood_risk_level"] = "MODERATE"
        else:
            telemetry["flood_risk_level"] = "LOW"

        return telemetry

    @classmethod
    def sync_external_feeds(
        cls,
        db: Session,
        include_usgs: bool = True,
        include_gdacs: bool = True,
        limit_per_source: int = 3,
    ) -> Dict[str, Any]:
        """Synchronizes live Open-Meteo weather/flood telemetry, USGS earthquakes, and GDACS alerts."""
        region = cls.get_or_create_region_state(db)
        telemetry = cls.fetch_live_weather_and_flood(region.latitude, region.longitude)
        region.weather_json = json.dumps(telemetry)
        region.last_feed_sync = datetime.datetime.utcnow()

        ingested = {"usgs": 0, "gdacs": 0, "weather_alerts": 0}

        if telemetry["flood_risk_level"] in ("HIGH", "CRITICAL"):
            alt_id = f"ALT-WX-{region.city_name.split(',')[0].strip().upper()[:8]}"
            existing_alt = db.query(AlertItem).filter(AlertItem.alert_id == alt_id).first()
            if not existing_alt:
                db.add(AlertItem(
                    alert_id=alt_id,
                    alert_type="WEATHER_FLOOD_ADVISORY",
                    severity="CRITICAL" if telemetry["flood_risk_level"] == "CRITICAL" else "WARNING",
                    title=f"Live Hydro-Meteorological Alert: {region.city_name.split(',')[0]}",
                    message=(
                        f"Open-Meteo detected precipitation {telemetry['precipitation_mm']} mm "
                        f"and river discharge {telemetry['river_discharge_m3s']} m3/s."
                    ),
                    related_entity_type="RegionState",
                    related_entity_id="active",
                    action_url="/map",
                ))
                ingested["weather_alerts"] += 1

        def _fetch_usgs():
            if not include_usgs:
                return []
            try:
                r = requests.get(
                    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson",
                    headers=HTTP_HEADERS,
                    timeout=8.0,
                )
                if r.status_code == 200:
                    return r.json().get("features", [])
            except Exception:
                pass
            return []

        def _fetch_gdacs():
            if not include_gdacs:
                return []
            try:
                r = requests.get(
                    "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ;FL;TC&alertlevel=Orange;Red",
                    headers=HTTP_HEADERS,
                    timeout=8.0,
                )
                if r.status_code == 200:
                    return r.json().get("features", [])
            except Exception:
                pass
            return []

        with ThreadPoolExecutor(max_workers=2) as pool:
            usgs_feats = pool.submit(_fetch_usgs).result()
            gdacs_feats = pool.submit(_fetch_gdacs).result()

        # Sort USGS by proximity to active region (surface nearest/most severe first)
        usgs_scored = []
        for feat in usgs_feats:
            coords = feat.get("geometry", {}).get("coordinates", [])
            props = feat.get("properties", {})
            if len(coords) < 2:
                continue
            lng, lat = float(coords[0]), float(coords[1])
            mag = float(props.get("mag") or 4.5)
            dist = haversine_distance_km(region.latitude, region.longitude, lat, lng)
            usgs_scored.append((dist, -mag, feat))
        usgs_scored.sort(key=lambda x: (x[0] > 2000, x[1], x[0]))

        for _, _, feat in usgs_scored[:limit_per_source]:
            fid = str(feat.get("id") or uuid.uuid4().hex[:8])
            dis_id = f"USGS-{fid[:16]}"
            coords = feat["geometry"]["coordinates"]
            props = feat["properties"]
            lng, lat = float(coords[0]), float(coords[1])
            mag = float(props.get("mag") or 4.5)
            place = props.get("place") or "Seismic Zone"
            sev = "CRITICAL" if mag >= 6.0 else ("HIGH" if mag >= 5.2 else "MEDIUM")
            area = round(math.pi * (max(2.0, mag * 2.5) ** 2), 1)
            poly = PopulationEstimationEngine.generate_circle_polygon(lat, lng, math.sqrt((area * 1_000_000) / math.pi))

            existing = db.query(DisasterEvent).filter(DisasterEvent.id == dis_id).first()
            if not existing:
                db.add(DisasterEvent(
                    id=dis_id,
                    disaster_type="Earthquake",
                    location_name=f"{place}",
                    latitude=round(lat, 5),
                    longitude=round(lng, 5),
                    severity=sev,
                    priority=sev,
                    description=f"[USGS Live Feed] Magnitude {mag:.1f} earthquake recorded at {place}.",
                    required_supplies=json.dumps([
                        {"type": "Emergency Kits", "quantity": 250, "unit": "units"},
                        {"type": "Medicine", "quantity": 120, "unit": "boxes"},
                        {"type": "Water", "quantity": 1500, "unit": "litres"},
                    ]),
                    affected_area_km2=area,
                    affected_polygon=json.dumps(poly),
                    reported_population=0,
                    estimated_population=int(mag * 450),
                    status="MONITORING",
                ))
                ingested["usgs"] += 1

        gdacs_type_map = {"EQ": "Earthquake", "FL": "Flood", "TC": "Cyclone"}
        for feat in gdacs_feats[:limit_per_source]:
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [])
            if len(coords) < 2 or not isinstance(coords[0], (int, float)):
                continue
            etype = props.get("eventtype", "FL")
            eid = props.get("eventid", uuid.uuid4().hex[:8])
            dis_id = f"GDACS-{etype}-{eid}"
            lng, lat = float(coords[0]), float(coords[1])
            alert_lvl = str(props.get("alertlevel") or "Orange").upper()
            sev = "CRITICAL" if alert_lvl == "RED" else "HIGH"
            country = props.get("country") or props.get("name") or "Global Alert Zone"
            d_type = gdacs_type_map.get(etype, "Flood")
            poly = PopulationEstimationEngine.generate_circle_polygon(lat, lng, 8000.0)

            if not db.query(DisasterEvent).filter(DisasterEvent.id == dis_id).first():
                db.add(DisasterEvent(
                    id=dis_id,
                    disaster_type=d_type,
                    location_name=f"{country}",
                    latitude=round(lat, 5),
                    longitude=round(lng, 5),
                    severity=sev,
                    priority=sev,
                    description=f"[GDACS {alert_lvl} Alert] {props.get('htmldescription') or props.get('name') or d_type}",
                    required_supplies=json.dumps([
                        {"type": "Food", "quantity": 1200, "unit": "packs"},
                        {"type": "Water", "quantity": 2000, "unit": "litres"},
                        {"type": "Emergency Kits", "quantity": 400, "unit": "units"},
                    ]),
                    affected_area_km2=201.1,
                    affected_polygon=json.dumps(poly),
                    reported_population=0,
                    estimated_population=3500,
                    status="MONITORING",
                ))
                ingested["gdacs"] += 1

        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="Live Telemetry Sync",
            action="SYNC_EXTERNAL_FEEDS",
            entity_type="RegionState",
            entity_id="active",
            old_state="{}",
            new_state=json.dumps({"city": region.city_name, "ingested": ingested, "flood_risk": telemetry["flood_risk_level"]}),
            justification="Synchronized live Open-Meteo, USGS, and GDACS real-world feeds",
        ))
        db.commit()
        return {"region": region.city_name, "weather": telemetry, "ingested": ingested}

    @classmethod
    def bootstrap_region(
        cls,
        db: Session,
        city_query: str = "Coimbatore, Tamil Nadu, India",
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        include_operational_scenario: bool = True,
        sync_feeds: bool = True,
    ) -> Dict[str, Any]:
        """
        Loads real OpenStreetMap road networks, real local facilities, fleet/volunteers/supplies,
        and an initial operational scenario for any chosen city/region.
        """
        if latitude is not None and longitude is not None:
            lat, lng = float(latitude), float(longitude)
            resolved_name = city_query.strip() or f"Sector ({lat:.4f}, {lng:.4f})"
        else:
            geo = GeocodingService.resolve_location(city_query)
            if not geo.get("latitude") or not geo.get("longitude"):
                raise ValueError(geo.get("ambiguity_message") or f"Could not resolve location '{city_query}'.")
            lat = float(geo["latitude"])
            lng = float(geo["longitude"])
            resolved_name = geo.get("formatted_address") or geo.get("location_name") or city_query

        city_short = resolved_name.split(",")[0].strip() or "Regional"

        # Clear stale regional operational data cleanly before loading target city
        for model in [AlertItem, SyncEvent, HazardEvent, RoutePlan, Mission, Vehicle, Volunteer, Supply, DisasterEvent, RoadSegment]:
            db.query(model).delete()
        db.commit()

        # Update active region metadata
        region = cls.get_or_create_region_state(db)
        region.city_name = resolved_name
        region.latitude = lat
        region.longitude = lng
        db.commit()

        # 1. Real OpenStreetMap Road Graph + Real Local Facilities
        with ThreadPoolExecutor(max_workers=2) as pool:
            roads_fut = pool.submit(cls._build_osm_road_segments, resolved_name, lat, lng)
            facs_fut = pool.submit(cls._discover_city_facilities, resolved_name, lat, lng)
            road_segments, node_map = roads_fut.result()
            facilities = facs_fut.result()

        for seg in road_segments:
            db.add(seg)
        db.commit()

        hub_primary = facilities[0]
        hub_med = facilities[1] if len(facilities) > 1 else facilities[0]
        hub_north = facilities[2] if len(facilities) > 2 else facilities[-1]

        # 2. Populate Real Local Supplies across regional depots
        supply_catalog = [
            ("Water", f"Purified Drinking Water Reserves", 6000, "litres", hub_primary),
            ("Food", f"High-Energy Emergency Ration Packs", 4500, "packs", hub_primary),
            ("Medicine", f"Trauma & Field Medical Kits", 450, "boxes", hub_med),
            ("Emergency Kits", f"Flood & Shelter Family Kits", 600, "units", hub_north),
            ("Blankets", f"Thermal Emergency Blankets", 900, "units", hub_north),
            ("Water", f"Portable Water Purification Tablets", 1800, "packs", hub_med),
        ]
        for idx, (itype, name, qty, unit, fac) in enumerate(supply_catalog, 1):
            db.add(Supply(
                supply_id=f"SUP-{idx:03d}",
                item_type=itype,
                name=name,
                quantity=qty,
                unit=unit,
                warehouse_location=fac["name"],
                latitude=fac["lat"],
                longitude=fac["lng"],
                expiry_date="2027-12-31",
                availability_status="AVAILABLE",
            ))

        # 3. Populate Heterogeneous Fleet at real regional hubs
        fleet_specs = [
            ("VEH-001", f"{city_short} Heavy Relief Truck 1", "Relief Truck", 8.0, 94.0, hub_primary),
            ("VEH-002", f"{city_short} Emergency Ambulance 1", "Ambulance", 2.0, 92.0, hub_med),
            ("VEH-003", f"{city_short} Supply Van Alpha", "Supply Van", 4.5, 88.0, hub_primary),
            ("VEH-004", f"{city_short} AeroSupply Drone 1", "Drone", 0.5, 100.0, hub_north),
            ("VEH-005", f"{city_short} 4x4 Rescue Ambulance 2", "Ambulance", 2.5, 85.0, hub_north),
        ]
        for vid, vname, vtype, cap, fuel, fac in fleet_specs:
            db.add(Vehicle(
                vehicle_id=vid,
                vehicle_name=vname,
                vehicle_type=vtype,
                capacity_tonnes=cap,
                current_location=fac["name"],
                latitude=fac["lat"],
                longitude=fac["lng"],
                fuel_level=fuel,
                availability="AVAILABLE",
            ))

        # 4. Populate Field Volunteer Force
        volunteer_specs = [
            ("VOL-001", "Dr. Kavya Raman", "+91 98420 11201", ["Triage Medical", "First Aid"], hub_med),
            ("VOL-002", "Arjun Selvam", "+91 98420 11202", ["Heavy Vehicle Driver", "Logistics"], hub_primary),
            ("VOL-003", "Meenakshi Sundaram", "+91 98420 11203", ["Swift-Water Rescue", "Evacuation"], hub_north),
            ("VOL-004", "Karthik Balan", "+91 98420 11204", ["Drone Recon", "Structural Search"], hub_primary),
            ("VOL-005", "Priya Darshini", "+91 98420 11205", ["First Aid", "Shelter Ops"], hub_med),
            ("VOL-006", "Senthil Nathan", "+91 98420 11206", ["Heavy Vehicle Driver", "Field Comms"], hub_north),
        ]
        for vol_id, name, phone, skills, fac in volunteer_specs:
            db.add(Volunteer(
                volunteer_id=vol_id,
                name=name,
                phone=phone,
                skills=json.dumps(skills),
                current_location=fac["name"],
                latitude=fac["lat"],
                longitude=fac["lng"],
                availability="AVAILABLE",
                status="ACTIVE",
            ))

        db.commit()

        scenario_summary = {}
        if include_operational_scenario and len(road_segments) >= 2:
            # Pick a realistic target sector ~2.5km from primary hub along the real road graph
            far_seg = max(
                road_segments,
                key=lambda s: haversine_distance_km(hub_primary["lat"], hub_primary["lng"], s.end_lat, s.end_lng),
            )
            mid_seg = road_segments[len(road_segments) // 2]

            dis_lat, dis_lng = far_seg.end_lat, far_seg.end_lng
            poly = PopulationEstimationEngine.generate_circle_polygon(dis_lat, dis_lng, 1200.0)
            dis_id = f"DIS-{uuid.uuid4().hex[:8].upper()}"
            db.add(DisasterEvent(
                id=dis_id,
                disaster_type="Flood",
                location_name=f"{far_seg.name} Sector, {city_short}",
                latitude=dis_lat,
                longitude=dis_lng,
                severity="HIGH",
                priority="CRITICAL",
                description=f"Active urban flooding alert near {far_seg.name} in {city_short}. Relief corridors synchronized.",
                required_supplies=json.dumps([
                    {"type": "Water", "quantity": 1200, "unit": "litres"},
                    {"type": "Food", "quantity": 900, "unit": "packs"},
                    {"type": "Medicine", "quantity": 60, "unit": "boxes"},
                ]),
                affected_area_km2=4.52,
                affected_polygon=json.dumps(poly),
                reported_population=650,
                estimated_population=1240,
                status="ACTIVE",
            ))

            # 1 Active Mission (already assigned & routed along real OSM streets)
            active_msn_id = f"MSN-{uuid.uuid4().hex[:8].upper()}"
            active_msn = Mission(
                mission_id=active_msn_id,
                disaster_id=dis_id,
                title=f"Emergency Relief Convoy — {city_short}",
                destination_name=f"{far_seg.name} Sector",
                destination_lat=dis_lat,
                destination_lng=dis_lng,
                pickup_point_name=hub_primary["name"],
                pickup_lat=hub_primary["lat"],
                pickup_lng=hub_primary["lng"],
                priority="CRITICAL",
                requested_supplies=json.dumps([
                    {"type": "Water", "quantity": 600, "unit": "litres"},
                    {"type": "Food", "quantity": 450, "unit": "packs"},
                ]),
                assigned_vehicle_id="VEH-001",
                assigned_volunteers=json.dumps(["VOL-002", "VOL-003"]),
                status="IN_PROGRESS",
                progress_notes=f"En route via real OSM arterial network from {hub_primary['name']}.",
            )
            db.add(active_msn)
            db.query(Vehicle).filter(Vehicle.vehicle_id == "VEH-001").update({"availability": "ASSIGNED", "current_mission_id": active_msn_id})
            db.query(Volunteer).filter(Volunteer.volunteer_id.in_(["VOL-002", "VOL-003"])).update({"availability": "ASSIGNED", "current_mission_id": active_msn_id}, synchronize_session=False)
            db.commit()

            route_plan = RoutingEngine.generate_route_plan(
                db=db,
                origin_name=hub_primary["name"],
                origin_lat=hub_primary["lat"],
                origin_lng=hub_primary["lng"],
                destination_name=active_msn.destination_name,
                destination_lat=dis_lat,
                destination_lng=dis_lng,
                mission_id=active_msn_id,
                route_type="RISK_AWARE",
            )
            active_msn.route_id = route_plan.route_id

            # Place 1 unconfirmed hazard on a segment IN the active route (so confirming triggers live dynamic re-routing!)
            try:
                active_seg_ids = json.loads(route_plan.segment_ids or "[]")
            except Exception:
                active_seg_ids = []
            target_haz_seg_id = active_seg_ids[len(active_seg_ids) // 2] if active_seg_ids else mid_seg.segment_id
            target_haz_seg = db.query(RoadSegment).filter(RoadSegment.segment_id == target_haz_seg_id).first() or mid_seg

            haz_id = f"HAZ-{uuid.uuid4().hex[:8].upper()}"
            db.add(HazardEvent(
                id=haz_id,
                disaster_id=dis_id,
                hazard_type="flood_water",
                severity="HIGH",
                confidence=0.91,
                latitude=round((target_haz_seg.start_lat + target_haz_seg.end_lat) / 2.0, 6),
                longitude=round((target_haz_seg.start_lng + target_haz_seg.end_lng) / 2.0, 6),
                source="AI detection",
                affected_road_segment_id=target_haz_seg.segment_id,
                status="UNCONFIRMED",
            ))

            # 1 Pending Mission (ready for MARL Resource Coordination & Dispatch)
            pending_msn_id = f"MSN-{uuid.uuid4().hex[:8].upper()}"
            db.add(Mission(
                mission_id=pending_msn_id,
                disaster_id=dis_id,
                title=f"Medical Triage Dispatch — {hub_med['name'][:36]}",
                destination_name=f"{far_seg.name} Relief Camp",
                destination_lat=dis_lat,
                destination_lng=dis_lng,
                pickup_point_name=hub_med["name"],
                pickup_lat=hub_med["lat"],
                pickup_lng=hub_med["lng"],
                priority="HIGH",
                requested_supplies=json.dumps([
                    {"type": "Medicine", "quantity": 50, "unit": "boxes"},
                    {"type": "Water", "quantity": 300, "unit": "litres"},
                ]),
                status="PENDING",
                progress_notes="Awaiting MARL vehicle & volunteer assignment.",
            ))

            db.add(AlertItem(
                alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                alert_type="NEW_HAZARD",
                severity="WARNING",
                title=f"Pending Verification: Flood Water on {target_haz_seg.name}",
                message=f"Road segment {target_haz_seg.segment_id} flagged along {active_msn_id}. Confirm to block & auto-reroute.",
                related_entity_type="HazardEvent",
                related_entity_id=haz_id,
                action_url="/hazards",
            ))
            scenario_summary = {
                "disaster_id": dis_id,
                "active_mission_id": active_msn_id,
                "pending_mission_id": pending_msn_id,
                "pending_hazard_id": haz_id,
                "active_route_id": route_plan.route_id,
            }

        db.add(AuditRecord(
            record_id=f"AUD-{uuid.uuid4().hex[:8].upper()}",
            timestamp=datetime.datetime.utcnow(),
            actor="Live Geospatial Bootstrapper",
            action="REGION_BOOTSTRAPPED",
            entity_type="RegionState",
            entity_id="active",
            old_state="{}",
            new_state=json.dumps({
                "city": resolved_name,
                "road_segments": len(road_segments),
                "facilities": len(facilities),
            }),
            justification=f"Loaded real OpenStreetMap roads and facilities for {resolved_name}",
        ))
        db.commit()

        feed_res = None
        if sync_feeds:
            feed_res = cls.sync_external_feeds(db=db, include_usgs=True, include_gdacs=True, limit_per_source=3)

        return {
            "status": "success",
            "city": resolved_name,
            "latitude": lat,
            "longitude": lng,
            "road_segments_loaded": len(road_segments),
            "facilities_discovered": facilities,
            "scenario": scenario_summary,
            "feeds": feed_res,
        }

    @classmethod
    def reset_clean_state(cls, db: Session) -> Dict[str, Any]:
        """Clears all operational records for clean production/benchmark state."""
        for model in [
            AlertItem, AuditRecord, SyncEvent, HazardEvent, RoutePlan,
            Mission, Vehicle, Volunteer, Supply, DisasterEvent, RoadSegment, IncidentDraft
        ]:
            db.query(model).delete()
        db.commit()
        return {"status": "success", "message": "Database reset to clean production state (0 operational rows)."}
