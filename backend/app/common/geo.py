"""Geospatial math utilities for Haversine distance and ETA estimation."""

import math

EARTH_RADIUS_KM = 6371.0
DEFAULT_CITY_SPEED_KMH = 25.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Return great-circle distance in kilometers between two GPS coordinates."""
    lat1_rad, lng1_rad = math.radians(lat1), math.radians(lng1)
    lat2_rad, lng2_rad = math.radians(lat2), math.radians(lng2)

    delta_lat = lat2_rad - lat1_rad
    delta_lng = lng2_rad - lng1_rad

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_KM * c


def estimate_eta_minutes(
    distance_km: float,
    speed_kmh: float = DEFAULT_CITY_SPEED_KMH,
) -> int:
    """Estimate arrival time in minutes for a given distance."""
    if distance_km <= 0:
        return 1
    minutes = round((distance_km / speed_kmh) * 60)
    return max(1, minutes)
