"""Geographic utilities using WGS84 latitude/longitude degrees.

Fixes TransitIQ's Euclidean degree-vs-metre distance bug by providing a single
Haversine + road-circuity utility shared across routes, constraints, and simulation.
"""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0088


def haversine_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    circuity: float = 1.0,
) -> float:
    """Return great-circle distance in km (optionally scaled by road circuity)."""
    if lat1 == lat2 and lon1 == lon2:
        return 0.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c * circuity


def travel_time_minutes(distance_km: float, speed_kmh: float) -> float:
    """Convert distance (km) and speed (km/h) to minutes."""
    if distance_km <= 0.0:
        return 0.0
    if speed_kmh <= 0.0:
        raise ValueError("speed_kmh must be > 0")
    return (distance_km / speed_kmh) * 60.0


def bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return initial compass bearing in degrees [0, 360)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)
    y = math.sin(d_lambda) * math.cos(phi2)
    x = (
        math.cos(phi1) * math.sin(phi2)
        - math.sin(phi1) * math.cos(phi2) * math.cos(d_lambda)
    )
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0
