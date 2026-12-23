"""End-to-end API contract tests for SMART TRANSIT backend."""

from __future__ import annotations


def test_health_and_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["docs"] == "/docs"

    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["database"] == "connected"


def test_swagger_openapi_docs(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    assert "/api/v1/buses" in paths
    assert "/api/v1/routes" in paths
    assert "/api/v1/stops" in paths
    assert "/api/v1/demand" in paths
    assert "/api/v1/demand/summary" in paths
    assert "/api/v1/dashboard/stats" in paths
    assert "/api/v1/allocations" in paths


def test_dashboard_stats(client):
    r = client.get("/api/v1/dashboard/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["total_buses"] == 250
    assert body["total_routes"] == 205
    assert body["total_stops"] == 220
    assert body["demand_records"] > 0
    assert len(body["hourly_demand"]) > 0
    hours = [h["hour"] for h in body["hourly_demand"]]
    assert len(hours) == len(set(hours)), "hourly_demand must not contain duplicate hours"
    assert body["active_alerts_total"] >= 1


def test_buses_crud_and_validation(client):
    # List
    buses = client.get("/api/v1/buses").json()
    assert len(buses) == 250

    # Create
    payload = {
        "bus_code": "BUS-TEST-99",
        "vehicle_type": "ev_bus",
        "capacity": 42,
        "seated_capacity": 32,
        "allowed_route_codes": ["R1", "R2"],
        "status": "active",
    }
    created = client.post("/api/v1/buses", json=payload)
    assert created.status_code == 201, created.text
    bus_id = created.json()["id"]
    assert created.json()["bus_code"] == "BUS-TEST-99"

    # Duplicate rejected (409)
    dup = client.post("/api/v1/buses", json=payload)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"

    # Invalid seated_capacity > capacity rejected (422)
    bad = client.post("/api/v1/buses", json={**payload, "bus_code": "BUS-BAD", "seated_capacity": 99})
    assert bad.status_code == 422

    # Unknown route code rejected (422)
    bad_route = client.post("/api/v1/buses", json={**payload, "bus_code": "BUS-BAD2", "allowed_route_codes": ["R999"]})
    assert bad_route.status_code == 422

    # Update + status patch
    upd = client.put(f"/api/v1/buses/{bus_id}", json={"capacity": 48})
    assert upd.status_code == 200
    assert upd.json()["capacity"] == 48

    patch = client.patch(f"/api/v1/buses/{bus_id}/status", json={"status": "maintenance"})
    assert patch.status_code == 200
    assert patch.json()["status"] == "maintenance"

    # Delete
    deleted = client.delete(f"/api/v1/buses/{bus_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/v1/buses/{bus_id}").status_code == 404


def test_routes_crud_with_haversine(client):
    routes = client.get("/api/v1/routes").json()
    assert len(routes) == 205
    assert routes[0]["total_distance_km"] > 5.0

    # Create new route using stop codes
    payload = {
        "route_code": "R-TEST-7",
        "name": "Test Airport Connector",
        "color_hex": "#14b8a6",
        "min_headway_min": 8,
        "max_headway_min": 20,
        "stops": [
            {"stop_code": "ST-MAJ", "seq": 0},
            {"stop_code": "ST-MGR", "seq": 1},
            {"stop_code": "ST-IND", "seq": 2},
        ],
    }
    created = client.post("/api/v1/routes", json=payload)
    assert created.status_code == 201, created.text
    rid = created.json()["id"]
    assert created.json()["stop_count"] == 3
    assert created.json()["total_distance_km"] > 5.0

    # Update route
    upd = client.put(f"/api/v1/routes/{rid}", json={"name": "Updated Airport Connector"})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Updated Airport Connector"

    # Gap in seq rejected
    bad_seq = client.post(
        "/api/v1/routes",
        json={
            **payload,
            "route_code": "R-BAD-SEQ",
            "stops": [
                {"stop_code": "ST-MAJ", "seq": 0},
                {"stop_code": "ST-MGR", "seq": 2},
            ],
        },
    )
    assert bad_seq.status_code == 422

    # Delete
    assert client.delete(f"/api/v1/routes/{rid}").status_code == 200
    assert client.get(f"/api/v1/routes/{rid}").status_code == 404


def test_demand_and_allocations_and_map(client):
    d = client.get("/api/v1/demand?route_code=R1&limit=10")
    assert d.status_code == 200
    assert d.json()["total"] > 0
    assert len(d.json()["items"]) == 10

    s = client.get("/api/v1/demand/summary")
    assert s.status_code == 200
    assert s.json()["total_boardings"] > 0
    assert len(s.json()["by_route"]) == 205

    bulk = client.post(
        "/api/v1/demand/bulk",
        json={
            "records": [
                {
                    "service_date": "2026-12-22",
                    "window_start_min": 480,
                    "route_code": "R1",
                    "stop_code": "ST-MAJ",
                    "boardings": 65.0,
                    "alightings": 12.0,
                }
            ]
        },
    )
    assert bulk.status_code == 201
    assert bulk.json()["inserted"] == 1

    runs = client.get("/api/v1/allocations")
    assert runs.status_code == 200
    assert len(runs.json()) >= 1
    detail = client.get(f"/api/v1/allocations/{runs.json()[0]['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["allocations"]) == 6

    topo = client.get("/api/v1/map/topology")
    assert topo.status_code == 200
    assert len(topo.json()["stops"]) == 220
    assert len(topo.json()["routes"]) == 205
