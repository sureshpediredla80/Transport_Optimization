"""Unit tests for Haversine geo utilities."""

from core.geo import bearing_degrees, haversine_km, travel_time_minutes


def test_haversine_same_point_zero():
    assert haversine_km(12.9776, 77.5713, 12.9776, 77.5713) == 0.0


def test_haversine_majestic_to_mg_road():
    dist = haversine_km(12.9776, 77.5713, 12.9756, 77.6066)
    # Straight-line distance is ~3.83 km (NOT ~0.035 degrees like TransitIQ's bug!)
    assert 3.5 < dist < 4.2
    road = haversine_km(12.9776, 77.5713, 12.9756, 77.6066, circuity=1.28)
    assert road > dist


def test_travel_time_and_bearing():
    assert round(travel_time_minutes(11.0, 22.0), 2) == 30.0
    bearing = bearing_degrees(12.9776, 77.5713, 12.9776, 77.6713)
    assert 85.0 <= bearing <= 95.0
