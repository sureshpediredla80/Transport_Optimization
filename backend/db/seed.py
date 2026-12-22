"""Realistic sample seed data generator for SMART TRANSIT (Bengaluru Metro Area).

Run standalone:
    python -m backend.db.seed
    python -m backend.db.seed --reset --days 30
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date, timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.schema import (
    Alert,
    AllocationItem,
    Bus,
    DemandHistory,
    OptimizationRun,
    Route,
    RouteStop,
    Scenario,
    Schedule,
    Stop,
)
from backend.db.session import SessionLocal, init_db
from core.config import get_settings
from core.geo import haversine_km, travel_time_minutes

# (stop_code, name, latitude, longitude, zone_type, is_depot)
SEED_STOPS: list[tuple[str, str, float, float, str, bool]] = [
    ("ST-MAJ", "Majestic Central Bus Stand", 12.9776, 77.5713, "transit_hub", True),
    ("ST-MGR", "MG Road Metro", 12.9756, 77.6066, "commercial", False),
    ("ST-IND", "Indiranagar 100ft Road", 12.9784, 77.6408, "commercial", False),
    ("ST-DOM", "Domlur Flyover", 12.9609, 77.6387, "commercial", False),
    ("ST-MAR", "Marathahalli Bridge", 12.9591, 77.6974, "transit_hub", False),
    ("ST-WFD", "Whitefield ITPL Gate", 12.9850, 77.7364, "industrial", True),
    ("ST-KOR", "Koramangala Sony Signal", 12.9352, 77.6245, "commercial", False),
    ("ST-SLK", "Silk Board Junction", 12.9177, 77.6238, "transit_hub", False),
    ("ST-HSR", "HSR Layout BDA Complex", 12.9116, 77.6474, "residential", False),
    ("ST-EC1", "Electronic City Phase 1", 12.8456, 77.6603, "industrial", False),
    ("ST-JAY", "Jayanagar 4th Block", 12.9250, 77.5938, "residential", False),
    ("ST-BSK", "Banashankari TTMC", 12.9255, 77.5468, "transit_hub", True),
    ("ST-YES", "Yeshwanthpur Metro", 13.0238, 77.5504, "transit_hub", False),
    ("ST-HEB", "Hebbal Flyover", 13.0358, 77.5970, "transit_hub", False),
    ("ST-KRP", "KR Puram Railway Station", 13.0012, 77.6762, "transit_hub", False),
    ("ST-MTR", "Mekhri Circle", 13.0110, 77.5844, "residential", False),
    ("ST-IIS", "IISc Campus Main Gate", 13.0219, 77.5671, "campus", False),
    ("ST-VIC", "Victoria Hospital", 12.9634, 77.5736, "hospital", False),
    ("ST-STJ", "St. John's Hospital", 12.9299, 77.6203, "hospital", False),
    ("ST-BLR", "Bellandur EcoSpace", 12.9279, 77.6762, "industrial", False),
    ("ST-SHN", "Shanthinagar TTMC", 12.9554, 77.5924, "transit_hub", False),
    ("ST-BTM", "BTM Layout 2nd Stage", 12.9166, 77.6101, "residential", False),
    ("ST-JPN", "JP Nagar 6th Phase", 12.9063, 77.5857, "residential", False),
    ("ST-MAL", "Malleshwaram 18th Cross", 13.0068, 77.5692, "residential", False),
    ("ST-HAL", "HAL Airport Gate", 12.9598, 77.6656, "commercial", False),
]

SEED_ROUTES: list[dict] = [
    {
        "route_code": "R1",
        "name": "Majestic – Whitefield IT Corridor",
        "description": "High-demand east-west commuter spine linking central transit hub to ITPL.",
        "color_hex": "#2563eb",
        "is_circular": False,
        "min_headway_min": 6,
        "max_headway_min": 20,
        "stops": ["ST-MAJ", "ST-MGR", "ST-IND", "ST-DOM", "ST-HAL", "ST-MAR", "ST-WFD"],
    },
    {
        "route_code": "R2",
        "name": "Majestic – Electronic City Express",
        "description": "Southbound tech corridor via Shanthinagar, Koramangala, and Silk Board.",
        "color_hex": "#10b981",
        "is_circular": False,
        "min_headway_min": 6,
        "max_headway_min": 20,
        "stops": ["ST-MAJ", "ST-SHN", "ST-STJ", "ST-KOR", "ST-SLK", "ST-EC1"],
    },
    {
        "route_code": "R3",
        "name": "Outer Ring Tech Feeder",
        "description": "Connects Whitefield, Marathahalli, Bellandur EcoSpace, HSR, and Silk Board.",
        "color_hex": "#8b5cf6",
        "is_circular": False,
        "min_headway_min": 8,
        "max_headway_min": 25,
        "stops": ["ST-WFD", "ST-KRP", "ST-MAR", "ST-BLR", "ST-HSR", "ST-SLK"],
    },
    {
        "route_code": "R4",
        "name": "North Campus & Airport Link",
        "description": "Links Majestic, Malleshwaram, IISc Campus, Yeshwanthpur, and Hebbal.",
        "color_hex": "#f59e0b",
        "is_circular": False,
        "min_headway_min": 10,
        "max_headway_min": 30,
        "stops": ["ST-MAJ", "ST-MAL", "ST-IIS", "ST-YES", "ST-MTR", "ST-HEB"],
    },
    {
        "route_code": "R5",
        "name": "South Residential – Hospital Loop",
        "description": "Serves Banashankari, JP Nagar, Jayanagar, BTM, and major hospitals.",
        "color_hex": "#ec4899",
        "is_circular": False,
        "min_headway_min": 10,
        "max_headway_min": 25,
        "stops": ["ST-BSK", "ST-JPN", "ST-JAY", "ST-BTM", "ST-STJ", "ST-VIC"],
    },
    {
        "route_code": "R6",
        "name": "Central City Circular",
        "description": "High-frequency urban loop connecting central business & transit nodes.",
        "color_hex": "#06b6d4",
        "is_circular": True,
        "min_headway_min": 8,
        "max_headway_min": 20,
        "stops": ["ST-MAJ", "ST-MGR", "ST-SHN", "ST-VIC", "ST-MAJ"],
    },
]

# Heterogeneous fleet (24 buses across 3 depots)
SEED_BUSES: list[dict] = [
    # Standard diesel/CNG buses (cap 50)
    *[
        {
            "bus_code": f"BUS-STD-{i:02d}",
            "vehicle_type": "standard",
            "capacity": 50,
            "seated_capacity": 36,
            "depot": "ST-MAJ" if i <= 4 else ("ST-WFD" if i <= 7 else "ST-BSK"),
            "routes": routes,
            "status": "maintenance" if i == 9 else "active",
            "cost": 46.0,
            "co2": 850.0,
            "range_km": 380.0,
        }
        for i, routes in enumerate(
            [
                ["R1", "R6"],
                ["R1", "R6"],
                ["R1", "R3"],
                ["R2", "R6"],
                ["R2", "R3"],
                ["R1", "R3"],
                ["R3", "R1"],
                ["R5", "R2"],
                ["R5", "R4"],
                ["R4", "R5"],
            ],
            start=1,
        )
    ],
    # Electric buses (cap 40, low CO2, range limit 220 km)
    *[
        {
            "bus_code": f"BUS-EV-{i:02d}",
            "vehicle_type": "ev_bus",
            "capacity": 40,
            "seated_capacity": 30,
            "depot": "ST-MAJ" if i <= 4 else "ST-WFD",
            "routes": routes,
            "status": "breakdown" if i == 6 else ("reserve" if i == 7 else "active"),
            "cost": 28.0,
            "co2": 45.0,
            "range_km": 220.0,
        }
        for i, routes in enumerate(
            [
                ["R1", "R2"],
                ["R2", "R6"],
                ["R4", "R6"],
                ["R4", "R1"],
                ["R3", "R1"],
                ["R3", "R2"],
                ["R1", "R2", "R3", "R6"],
            ],
            start=1,
        )
    ],
    # Minibuses (cap 24)
    *[
        {
            "bus_code": f"BUS-MINI-{i:02d}",
            "vehicle_type": "minibus",
            "capacity": 24,
            "seated_capacity": 18,
            "depot": "ST-BSK" if i <= 2 else "ST-MAJ",
            "routes": routes,
            "status": "reserve" if i == 4 else "active",
            "cost": 24.0,
            "co2": 480.0,
            "range_km": 280.0,
        }
        for i, routes in enumerate(
            [["R5", "R6"], ["R5", "R4"], ["R4", "R6"], ["R3", "R4", "R5", "R6"]],
            start=1,
        )
    ],
    # Shuttles (cap 16)
    *[
        {
            "bus_code": f"BUS-SHT-{i:02d}",
            "vehicle_type": "shuttle",
            "capacity": 16,
            "seated_capacity": 14,
            "depot": "ST-WFD" if i == 1 else "ST-MAJ",
            "routes": routes,
            "status": "active",
            "cost": 18.0,
            "co2": 320.0,
            "range_km": 240.0,
        }
        for i, routes in enumerate([["R3", "R6"], ["R6", "R4"], ["R6", "R5"]], start=1)
    ],
]

SEED_SCENARIOS: list[dict] = [
    {
        "name": "Normal Operations",
        "description": "Baseline weekday demand, normal weather, full active fleet.",
        "config": {"demand_multiplier": {"*": 1.0}, "unavailable_buses": [], "route_delays": {}},
    },
    {
        "name": "Morning Peak Surge",
        "description": "1.45× ridership surge across transit hubs and IT corridors.",
        "config": {
            "demand_multiplier": {"*": 1.25, "ST-MAJ": 1.55, "ST-SLK": 1.50, "ST-MAR": 1.45},
            "unavailable_buses": [],
            "route_delays": {"R1": 4, "R2": 5},
        },
    },
    {
        "name": "Heavy Rain Disruption",
        "description": "Monsoon rainfall increasing travel times and metro/bus spillover.",
        "config": {
            "weather_code": "heavy_rain",
            "demand_multiplier": {"*": 1.20},
            "route_delays": {"R1": 10, "R2": 12, "R3": 8},
        },
    },
    {
        "name": "EV Fleet Breakdown",
        "description": "Two electric buses go out of service at 08:00 AM.",
        "config": {
            "unavailable_buses": {"BUS-EV-01": 480, "BUS-EV-06": 480},
            "demand_multiplier": {"*": 1.0},
            "route_delays": {},
        },
    },
    {
        "name": "Stadium & Tech Event",
        "description": "Major evening event driving 1.9× spike on MG Road and Indiranagar.",
        "config": {
            "event_intensity": 0.9,
            "demand_multiplier": {"ST-MGR": 1.9, "ST-IND": 1.75, "ST-MAJ": 1.4},
            "route_delays": {"R1": 6, "R6": 8},
        },
    },
]


def _zone_time_profile(zone: str, hour: float) -> float:
    """Realistic passenger arrival intensity multiplier by zone type and hour."""
    am_peak = math.exp(-((hour - 8.75) ** 2) / 1.8)
    lunch = 0.45 * math.exp(-((hour - 13.0) ** 2) / 2.0)
    pm_peak = math.exp(-((hour - 18.25) ** 2) / 2.2)
    base = 0.28
    if zone == "residential":
        return base + 1.55 * am_peak + 0.35 * lunch + 0.55 * pm_peak
    if zone in ("industrial", "commercial"):
        return base + 0.65 * am_peak + 0.55 * lunch + 1.65 * pm_peak
    if zone == "transit_hub":
        return base + 1.45 * am_peak + 0.65 * lunch + 1.55 * pm_peak
    if zone == "campus":
        return base + 1.15 * am_peak + 0.70 * lunch + 0.95 * pm_peak
    return base + 0.75 * am_peak + 0.85 * lunch + 0.60 * pm_peak


def _alight_prob_for_zone(zone: str) -> float:
    return {
        "transit_hub": 0.42,
        "industrial": 0.40,
        "commercial": 0.34,
        "campus": 0.30,
        "hospital": 0.28,
        "residential": 0.22,
    }.get(zone, 0.25)


def seed_database(db: Session, *, reset: bool = False, days: int = 14, seed: int = 42) -> bool:
    """Seed SQLite with realistic Bengaluru city transit data."""
    if not reset and db.scalar(select(Stop.id).limit(1)) is not None:
        return False

    if reset:
        for model in (
            Alert,
            AllocationItem,
            OptimizationRun,
            DemandHistory,
            Schedule,
            Bus,
            RouteStop,
            Route,
            Scenario,
            Stop,
        ):
            db.query(model).delete()
        db.commit()

    settings = get_settings()
    rng = np.random.default_rng(seed)

    # 1. Stops
    stop_objs: dict[str, Stop] = {}
    for code, name, lat, lon, zone, is_depot in SEED_STOPS:
        s = Stop(
            stop_code=code,
            name=name,
            latitude=lat,
            longitude=lon,
            zone_type=zone,
            is_depot=is_depot,
        )
        db.add(s)
        stop_objs[code] = s
    db.flush()

    # 2. Routes + Haversine route_stops
    route_objs: dict[str, Route] = {}
    for rdata in SEED_ROUTES:
        r = Route(
            route_code=rdata["route_code"],
            name=rdata["name"],
            description=rdata["description"],
            color_hex=rdata["color_hex"],
            is_circular=rdata["is_circular"],
            is_active=True,
            min_headway_min=rdata["min_headway_min"],
            max_headway_min=rdata["max_headway_min"],
            target_load_factor=0.85,
        )
        prev: Stop | None = None
        for seq, scode in enumerate(rdata["stops"]):
            cur = stop_objs[scode]
            if seq == 0 or prev is None:
                dist_km, seg_min = 0.0, 0.0
            else:
                dist_km = haversine_km(
                    prev.latitude,
                    prev.longitude,
                    cur.latitude,
                    cur.longitude,
                    circuity=settings.road_circuity_factor,
                )
                seg_min = travel_time_minutes(dist_km, settings.default_service_speed_kmh)
            r.route_stops.append(
                RouteStop(
                    stop_id=cur.id,
                    seq=seq,
                    distance_km_from_prev=round(dist_km, 4),
                    seg_time_min=round(seg_min, 2),
                    alight_probability=_alight_prob_for_zone(cur.zone_type),
                    base_dwell_sec=25.0 if cur.zone_type == "transit_hub" else 18.0,
                )
            )
            prev = cur
        db.add(r)
        route_objs[r.route_code] = r
    db.flush()

    # 3. Buses
    bus_objs: list[Bus] = []
    route_to_buses: dict[str, list[Bus]] = {rc: [] for rc in route_objs}
    for bdata in SEED_BUSES:
        depot = stop_objs[bdata["depot"]]
        b = Bus(
            bus_code=bdata["bus_code"],
            vehicle_type=bdata["vehicle_type"],
            capacity=bdata["capacity"],
            seated_capacity=bdata["seated_capacity"],
            depot_stop_id=depot.id,
            allowed_route_codes_json=json.dumps(sorted(bdata["routes"])),
            status=bdata["status"],
            operating_cost_per_km=bdata["cost"],
            co2_g_per_km=bdata["co2"],
            max_range_km=bdata["range_km"],
        )
        db.add(b)
        bus_objs.append(b)
        if b.status == "active":
            for rc in bdata["routes"]:
                route_to_buses[rc].append(b)
    db.flush()

    # 4. Baseline schedules (06:00–22:00 every 25–35 min per route)
    trip_idx = 1
    for rcode, r in route_objs.items():
        candidates = route_to_buses[rcode] or [b for b in bus_objs if b.status == "active"][:2]
        headway = 20 if rcode in ("R1", "R2") else (25 if rcode in ("R3", "R6") else 30)
        dep = 360  # 06:00
        i = 0
        while dep <= 1320:  # 22:00
            assigned = candidates[i % len(candidates)]
            db.add(
                Schedule(
                    plan_name="baseline",
                    trip_code=f"{rcode}-T{trip_idx:03d}",
                    route_id=r.id,
                    bus_id=assigned.id,
                    departure_min=float(dep),
                    is_active=True,
                    source="imported",
                )
            )
            dep += headway
            trip_idx += 1
            i += 1
    db.flush()

    # 5. Built-in scenarios
    scenario_objs: list[Scenario] = []
    for sdata in SEED_SCENARIOS:
        sc = Scenario(
            name=sdata["name"],
            description=sdata["description"],
            config_json=json.dumps(sdata["config"]),
            is_builtin=True,
        )
        db.add(sc)
        scenario_objs.append(sc)
    db.flush()

    # 6. Historical passenger demand (30-min windows, 06:00–21:30 across `days`)
    today = date.today()
    demand_rows: list[DemandHistory] = []
    route_base_scale = {"R1": 24.0, "R2": 22.0, "R3": 18.0, "R4": 13.0, "R5": 14.0, "R6": 16.0}
    for d_offset in range(days - 1, -1, -1):
        svc_date = today - timedelta(days=d_offset)
        dow = svc_date.weekday()
        is_weekend = dow >= 5
        is_holiday = d_offset == 9
        weather_roll = rng.random()
        if weather_roll < 0.14:
            weather_code, rainfall_mm, w_mult = "rain", float(rng.uniform(4.0, 16.0)), 1.16
        elif weather_roll < 0.18:
            weather_code, rainfall_mm, w_mult = "heavy_rain", float(rng.uniform(18.0, 42.0)), 1.24
        else:
            weather_code, rainfall_mm, w_mult = "clear", 0.0, 1.0
        temp_c = round(float(rng.normal(26.5 if weather_code == "clear" else 22.5, 2.2)), 1)
        event_day = d_offset in (2, 11)
        day_mult = 0.68 if (is_weekend or is_holiday) else 1.0

        for rdata in SEED_ROUTES:
            rcode = rdata["route_code"]
            r = route_objs[rcode]
            base_scale = route_base_scale.get(rcode, 15.0)
            unique_stops = list(dict.fromkeys(rdata["stops"]))
            for ws in range(360, 1320, 30):
                hour = ws / 60.0
                hh, mm = divmod(ws, 60)
                ts_iso = f"{svc_date.isoformat()}T{hh:02d}:{mm:02d}:00"
                ev_int = 0.85 if (event_day and 17.5 <= hour <= 20.5 and rcode in ("R1", "R6")) else 0.0
                for scode in unique_stops:
                    st = stop_objs[scode]
                    zone_mult = _zone_time_profile(st.zone_type, hour)
                    hub_boost = 1.35 if st.zone_type == "transit_hub" else 1.0
                    ev_boost = 1.0 + 0.55 * ev_int
                    mu = base_scale * zone_mult * hub_boost * day_mult * w_mult * ev_boost
                    boardings = max(1.0, float(rng.poisson(max(1.0, mu))))
                    alightings = max(
                        0.0,
                        round(boardings * _alight_prob_for_zone(st.zone_type) * float(rng.uniform(0.7, 1.35)), 1),
                    )
                    demand_rows.append(
                        DemandHistory(
                            timestamp_iso=ts_iso,
                            service_date=svc_date.isoformat(),
                            day_of_week=dow,
                            window_start_min=ws,
                            window_width_min=30,
                            route_id=r.id,
                            stop_id=st.id,
                            boardings=round(boardings, 1),
                            alightings=alightings,
                            weather_code=weather_code,
                            temperature_c=temp_c,
                            rainfall_mm=round(rainfall_mm, 1),
                            is_holiday=is_holiday,
                            event_intensity=ev_int,
                            data_source="synthetic",
                        )
                    )
    db.bulk_save_objects(demand_rows)
    db.flush()

    # 7. Sample baseline fleet allocation record
    run = OptimizationRun(
        name="Initial Baseline Snapshot",
        scenario_id=scenario_objs[0].id if scenario_objs else None,
        target_date=today.isoformat(),
        solver_type="baseline",
        status="completed",
        objective_weights_json=json.dumps(
            {"unmet_demand": 1.0, "wait_time": 0.8, "operating_cost": 0.3, "deadhead_cost": 0.2}
        ),
        explanation_summary=(
            "Baseline fixed-headway schedule seeded across 6 routes and 24 buses. "
            "Ready for Scikit-learn demand forecasting and OR-Tools dynamic reallocation."
        ),
        is_applied=True,
    )
    for rcode, hw, cnt in [("R1", 20, 6), ("R2", 20, 5), ("R3", 25, 4), ("R4", 30, 3), ("R5", 30, 3), ("R6", 25, 3)]:
        run.allocations.append(
            AllocationItem(
                action_type="fleet_sizing",
                to_route_id=route_objs[rcode].id,
                allocated_buses=cnt,
                headway_min=float(hw),
                time_block="06:00-22:00",
                reason="Initial baseline fleet allocation",
                tradeoff="Fixed headway ignores peak-hour surges",
                constraints_ok=True,
            )
        )
    db.add(run)
    db.flush()

    # 8. Sample operational alerts
    broken_bus = next((b for b in bus_objs if b.status == "breakdown"), None)
    alerts = [
        Alert(
            run_id=run.id,
            severity="high",
            alert_type="OVERCROWDING",
            route_id=route_objs["R1"].id,
            stop_id=stop_objs["ST-MAJ"].id,
            metric_value=18.0,
            message="Morning peak boardings on R1 at Majestic exceed baseline bus capacity by ~18 passengers.",
        ),
        Alert(
            run_id=run.id,
            severity="high",
            alert_type="BUS_BREAKDOWN",
            route_id=route_objs["R3"].id,
            bus_id=broken_bus.id if broken_bus else None,
            metric_value=1.0,
            message="BUS-EV-06 reported offline for battery inverter inspection; R3 spare capacity reduced.",
        ),
        Alert(
            run_id=run.id,
            severity="medium",
            alert_type="DELAY",
            route_id=route_objs["R2"].id,
            stop_id=stop_objs["ST-SLK"].id,
            metric_value=7.5,
            message="Recurring 7.5 min evening congestion delay detected on R2 at Silk Board Junction.",
        ),
        Alert(
            run_id=run.id,
            severity="low",
            alert_type="NEAR_CAPACITY",
            route_id=route_objs["R6"].id,
            stop_id=stop_objs["ST-MGR"].id,
            metric_value=0.91,
            message="Central City Circular (R6) operating near 91% load factor during 18:00–19:30 window.",
        ),
    ]
    db.add_all(alerts)
    db.commit()
    return True


def seed_if_empty(db: Session) -> bool:
    return seed_database(db, reset=False, days=14)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed SMART TRANSIT SQLite database.")
    parser.add_argument("--reset", action="store_true", help="Wipe existing rows before seeding")
    parser.add_argument("--days", type=int, default=14, help="Days of synthetic demand history to generate")
    args = parser.parse_args()
    init_db()
    with SessionLocal() as db:
        did_seed = seed_database(db, reset=args.reset, days=max(1, args.days))
    if did_seed:
        print(f"Seeded SMART TRANSIT database with {args.days} day(s) of demand history.")
    else:
        print("Database already populated (pass --reset to re-seed).")


if __name__ == "__main__":
    main()
