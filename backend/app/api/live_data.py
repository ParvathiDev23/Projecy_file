import json
from typing import Any, Dict, Optional
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.models.models import (
    DisasterEvent,
    HazardEvent,
    Mission,
    RoadSegment,
    Supply,
    Vehicle,
    Volunteer,
)
from backend.app.services.live_data_service import LiveDataService
from backend.app.services.ws_manager import manager

router = APIRouter(prefix="/api/live", tags=["Live Region & Real-World Feeds"])


@router.get("/region-status")
def get_region_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns active city/region coordinates, live Open-Meteo weather telemetry, and entity counts."""
    region = LiveDataService.get_or_create_region_state(db)
    try:
        weather = json.loads(region.weather_json or "{}")
    except Exception:
        weather = {}

    return {
        "city_name": region.city_name,
        "latitude": region.latitude,
        "longitude": region.longitude,
        "weather": weather,
        "last_feed_sync": region.last_feed_sync.isoformat() if region.last_feed_sync else None,
        "counts": {
            "roads": db.query(RoadSegment).count(),
            "disasters": db.query(DisasterEvent).count(),
            "hazards": db.query(HazardEvent).count(),
            "missions": db.query(Mission).count(),
            "vehicles": db.query(Vehicle).count(),
            "volunteers": db.query(Volunteer).count(),
            "supplies": db.query(Supply).count(),
        },
    }


@router.post("/bootstrap-region")
def bootstrap_region(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Loads real OpenStreetMap road networks, local facilities, fleet, and live feeds for any city."""
    city = str(payload.get("city") or "Coimbatore, Tamil Nadu, India").strip()
    lat = payload.get("latitude")
    lng = payload.get("longitude")
    include_scenario = bool(payload.get("include_operational_scenario", True))
    sync_feeds = bool(payload.get("sync_feeds", True))

    try:
        res = LiveDataService.bootstrap_region(
            db=db,
            city_query=city,
            latitude=float(lat) if lat is not None else None,
            longitude=float(lng) if lng is not None else None,
            include_operational_scenario=include_scenario,
            sync_feeds=sync_feeds,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Failed to bootstrap region: {err}")

    manager.broadcast_sync("REGION_UPDATED", {"city": res["city"], "roads": res["road_segments_loaded"]})
    return res


@router.post("/sync-external-feeds")
def sync_external_feeds(
    payload: Optional[Dict[str, Any]] = Body(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Fetches real-time Open-Meteo weather/flood telemetry, USGS earthquakes, and GDACS alerts."""
    opts = payload or {}
    res = LiveDataService.sync_external_feeds(
        db=db,
        include_usgs=bool(opts.get("include_usgs", True)),
        include_gdacs=bool(opts.get("include_gdacs", True)),
        limit_per_source=int(opts.get("limit_per_source", 3)),
    )
    manager.broadcast_sync("FEEDS_SYNCED", res)
    return res


@router.post("/reset-clean")
def reset_clean_state(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Resets operational database tables to 0 rows for clean benchmark mode."""
    res = LiveDataService.reset_clean_state(db)
    manager.broadcast_sync("STATE_RESET", res)
    return res
