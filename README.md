# SMART TRANSIT – AI Powered Public Transport Optimizer

Full-stack AI-powered public transport demand forecasting, dynamic bus fleet allocation, and interactive simulation platform built with **React + Vite + Material UI**, **FastAPI**, **SQLite**, **Scikit-learn**, and **Google OR-Tools**.

---

## Architecture

```text
+-------------------------------------------------------------------+
|  Frontend: React 18 + Vite + Material UI (White Glassmorphism)    |
|  Recharts (Line / Area / Bar) · Leaflet + OpenStreetMap           |
|  Proxy /api -> http://127.0.0.1:8000                              |
+---------------------------------+---------------------------------+
                                  | HTTP / JSON
                                  v
+-------------------------------------------------------------------+
|  Backend: FastAPI + Pydantic v2 + SQLAlchemy 2.0 (WAL SQLite)     |
|  /api/v1/{health, dashboard, stops, routes, buses, demand,        |
|           forecast, optimize, simulation, allocations, map}       |
+----------+----------------------+----------------------+----------+
           |                      |                      |
           v                      v                      v
+-------------------+  +----------------------+  +------------------+
| ml/ (Scikit-learn)|  | optimization/        |  | simulation/      |
| - Causal lags     |  | - Google OR-Tools    |  | - Peak periods   |
| - HistGBR / RF /  |  |   CP-SAT solver      |  | - Utilization &  |
|   Ridge + P10/P90 |  | - Greedy fallback    |  |   wait-time est. |
| - Temporal holdout|  | - Hard constraint    |  | - Overcrowding   |
|   (MAE, RMSE, R2) |  |   validation         |  |   & reallocation |
+-------------------+  +----------------------+  +------------------+
           |                      |                      |
           +----------------------+----------------------+
                                  |
                                  v
                    data/smart_transit.db (SQLite)
```

---

## Implemented Features

1. **Overview Dashboard** — Live KPI cards, hourly passenger demand trend, route-wise demand bar chart, and active operational alerts.
2. **Passenger Demand Forecasting (`ml/`)** — Causal feature engineering (`route_code`, `stop_code`, `zone_type`, `weather_code`, cyclical `hour` & `day_of_week`, `lag_1..3_window`, `rolling_mean_3`, `lag_same_window_prev_day`), temporal 80/20 holdout evaluation (`MAE`, `RMSE`, `MAPE`, `R²`), `HistGradientBoostingRegressor` / `RandomForestRegressor` / `Ridge` benchmarking against `BaselineMeanModel`, `P10`–`P90` uncertainty bands, and saved `.joblib` model artifacts.
3. **Dynamic Bus Fleet Allocation (`optimization/`)** — Google OR-Tools CP-SAT solver allocating available (`active` / `reserve`) buses to routes based on predicted demand and bus capacities, enforcing single-route-per-bus exclusivity, route compatibility, and total fleet limits, with automatic demand-proportional greedy fallback when CP-SAT is infeasible.
4. **Route Management** — Full CRUD for routes and ordered stops with automatic Haversine × road-circuity (`1.28`) distance and travel-time calculation.
5. **Bus Management** — Full CRUD and quick status switching (`active`, `reserve`, `maintenance`, `breakdown`) for heterogeneous fleets (`standard`, `ev_bus`, `minibus`, `shuttle`).
6. **Interactive Transport Map** — Leaflet + OpenStreetMap displaying active routes, depots, stop popups, route filter chips, and demand-intensity scaling.
7. **Demand & Fleet Simulation (`simulation/`)** — Interactive peak-period simulation (`morning_peak`, `afternoon_peak`, `evening_peak`, `off_peak`) with operator demand multipliers, available bus count overrides, overcrowding detection, OR-Tools reallocation comparison, and explicit `SIMULATED_SCENARIO` labeling separate from `actual_historical_avg_pax`.
8. **Performance Analytics** — ML model MAE/RMSE benchmark comparison, top 10 busiest stops, and historical fleet optimization run log.

---

## Folder Structure

```text
smart-transit/
├── core/                   # Config, Haversine geo utils, time utils, exceptions, JSON serializer
├── backend/
│   ├── main.py             # FastAPI app factory, CORS, centralized error handlers, Swagger
│   ├── db/                 # SQLAlchemy 2.0 session (WAL), schema, Bengaluru 30-day seed generator
│   ├── repositories/       # Isolated SQLite data-access layer
│   ├── schemas/            # Pydantic v2 request/response DTOs
│   ├── services/           # Business logic bridging DB, ML, OR-Tools, and Simulation
│   └── api/v1/             # REST routers (/api/v1/*)
├── ml/                     # Scikit-learn feature engineering, training CLI, evaluator
├── optimization/           # Google OR-Tools CP-SAT fleet solver & greedy fallback
├── simulation/             # Peak-period demand simulation & reallocation engine
├── tests/                  # Pytest suite (API, DB CRUD, geo, ML causality, OR-Tools, simulation)
└── frontend/               # React 18 + Vite + Material UI (White Glassmorphism) + Recharts + Leaflet
```

---

## Installation & Execution

### Prerequisites
- Python 3.11+ (tested on Python 3.12.10)
- Node.js 18+ and npm

### 1. Backend Setup (FastAPI + SQLite + ML + OR-Tools)
```bash
cd smart-transit
python -m venv .venv
.venv\Scripts\activate          # Windows (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt

# Seed 30 days of clearly labelled synthetic transport data & train the ML model
python -m ml.train_demand --algorithm auto --seed-days 30 --seed 42

# Start FastAPI server
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc

### 2. Frontend Setup (React + Vite + Material UI)
```bash
cd smart-transit/frontend
npm install
npm run dev
```
- **Dashboard URL:** http://localhost:3000

### 3. Run Automated Tests
```bash
cd smart-transit
pytest -v
```

---

## End-to-End Demo Instructions

1. **Overview Dashboard:** Open http://localhost:3000 to view live KPIs (`24` buses, `6` routes, `25` stops), the 16-hour demand curve (`06:00`–`21:00`), route-wise demand bars, and active alerts.
2. **Demand Forecasting:** Navigate to **Demand Forecasting**, filter by route (`R1`) or weather (`rain` / `heavy_rain`), and click **Retrain Model** to run temporal holdout training and view Actual vs. Predicted demand with `P10`–`P90` bands.
3. **Fleet Allocation (OR-Tools):** Navigate to **Fleet Allocation**, adjust the **Demand Multiplier** slider (e.g., `1.5×`), and click **Optimize Fleet** to compare Existing vs. Optimized bus assignments, wait times, and unmet demand. Set **Min Buses / Active Route** to `4` to observe the automatic `fallback_greedy` strategy.
4. **Route & Bus Management:** Use **Route Management** and **Bus Management** to search, filter, toggle route active status, switch a bus to `maintenance` or `breakdown`, or create/delete records in SQLite.
5. **Interactive Map:** Open **Interactive Map** to inspect OpenStreetMap corridors, depots, stop demand intensity, and route filter chips.
6. **Simulation:** Open **Simulation**, switch between `Morning Peak`, `Afternoon Peak`, `Evening Peak`, and `Off-Peak`, adjust **Available Buses**, and click **Run Simulation** to compare original vs. OR-Tools reallocated wait times and utilization.
7. **Analytics:** Open **Analytics** to inspect ML model MAE/RMSE benchmarks, top 10 busiest stops, and saved optimization runs.
