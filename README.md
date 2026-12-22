# SMART TRANSIT – AI Powered Public Transport Optimizer

Full-stack AI-powered public transport demand forecasting, dynamic bus fleet allocation, and interactive simulation platform.

## Tech Stack
- **Frontend:** React 18, Vite, Material UI (MUI v6), Recharts, Leaflet + OpenStreetMap
- **Backend:** Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2
- **Machine Learning:** Scikit-learn (`HistGradientBoostingRegressor`, `RandomForestRegressor`, `Ridge`)
- **Optimization:** Google OR-Tools (CP-SAT solver + greedy fallback)
- **Database:** SQLite (auto-seeded on first startup)

## Modules
1. **Overview Dashboard** — Live KPIs, hourly demand trend, route-wise demand, and active alerts
2. **Demand Forecasting** — Scikit-learn regression with causal lag features, P10–P90 intervals, MAE/RMSE evaluation, and Actual vs. Predicted charts
3. **Dynamic Fleet Allocation** — Google OR-Tools CP-SAT bus-to-route optimization minimizing overcrowding, wait time, and operational cost
4. **Route Management** — CRUD for transit corridors, ordered stops, and Haversine distances
5. **Bus Management** — CRUD & status management for heterogeneous fleets (`standard`, `ev_bus`, `minibus`, `shuttle`)
6. **Interactive Map** — Leaflet + OpenStreetMap route topology, depots, and demand intensity
7. **Simulation** — Peak-period (`morning_peak`, `afternoon_peak`, `evening_peak`, `off_peak`) demand simulation with overcrowding detection and dynamic reallocation
8. **Analytics** — ML model benchmarks, busiest stops, and optimization run history

## Quickstart

### 1. Backend (FastAPI + ML + OR-Tools)
```bash
cd smart-transit
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt

# Seed 30 days of synthetic transport data & train the ML model
python -m ml.train_demand --algorithm auto --seed-days 30 --seed 42

# Start FastAPI server (Swagger UI: http://127.0.0.1:8000/docs)
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend (React + Vite + Material UI)
```bash
cd smart-transit/frontend
npm install
npm run dev
```
Open **http://localhost:3000** in your browser.

### 3. Run Tests
```bash
cd smart-transit
pytest -v
```
