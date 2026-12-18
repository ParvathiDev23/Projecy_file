# AI-Based Disaster Relief and Autonomous Routing System

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19+-61DAFB?logo=react&logoColor=black)](https://reactjs.org/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-00ffff?logo=ultralytics)](https://ultralytics.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An end-to-end emergency logistics decision-support, AI incident intake, and autonomous hazard-aware routing platform built in strict adherence to the IEEE research paper:

> **"AI-BASED DISASTER RELIEF AND AUTONOMOUS ROUTING SYSTEM"**  
> *Dr. Baskaran K R, Supritha Seenivasan, Sumitha B.K, Parvathi V, Rajeshwari S*  
> *Department of Information Technology, Hindusthan College of Engineering and Technology, Coimbatore, Tamil Nadu, India.*

---

## 1. Abstract & System Philosophy

Natural disasters such as floods, cyclones, landslides, and earthquakes rapidly invalidate transportation routes and disable communications infrastructure. Conventional emergency response relies on manual reports and static dispatch, causing critical delays.

This platform connects:
1. **AI Emergency Incident Coordinator (`Gemini + Rule-Based Fallback`):** Extracts structured incidents from plain-language reports (English, Tamil, Thanglish) or guided intake, estimates geodesic affected zones and population impact, and compares required supplies against real warehouse inventory.
2. **Edge Computer Vision (`Ultralytics YOLOv8`):** Real-time recognition of `flood_water`, `debris`, `blocked_road`, `damaged_structure`, and `fallen_tree` with bounding-box annotations on uploaded photos or bundled field camera samples.
3. **Perception-to-State Decoupling:** AI detections enter an `UNCONFIRMED` `HazardEvent` queue and require human verification before blocking roads.
4. **Live Geospatial Data & OpenStreetMap Streets:** Loads real curved street graphs via **OSRM**, discovers local hospitals/transit depots via **Photon / Nominatim**, and syncs live weather & river flood telemetry (**Open-Meteo + GloFAS**), earthquakes (**USGS**), and global disaster alerts (**GDACS**) for **any city on demand**.
5. **Hazard-Aware Road Network Graph $G=(V,E)$ & Dynamic Re-Routing:** Risk-aware Dijkstra pathfinding with infinite blockage cost, automatic route invalidation, alternative detour computation, and delta analytics ($\Delta \text{ETA}$, $\Delta \text{distance}$, $\Delta \text{risk}$).
6. **Multi-Agent Reinforcement Learning (MARL):** Cooperative reward policy pairing relief vehicles and volunteer teams.
7. **Deterministic Safety Rule Engine:** 8 non-negotiable physical constraints enforcing zero blocked-segment or overweight dispatches.
8. **Offline-First Synchronization & Live WebSockets:** Real-time UI broadcasts over `/ws` when online, plus `localStorage` edge queueing and logical-timestamp conflict detection when offline.

---

## 2. System Architecture

```
[ Operator Chat / Live Feeds ] ──► [ AI Incident Coordinator ] ──► [ Disaster & Mission Setup ]
  (Gemini + Deterministic Math)      (OSM / USGS / GDACS / Open-Meteo)         │
                                                                               ▼
[ Field Cameras / Drones ] ──► [ YOLOv8 Detection ] ──► [ Human Confirm ] ──► [ Road Graph G=(V,E) ]
                                                                               │
                                                                               ▼
[ MARL Resource Coordination ] ──► [ Routing Engine ] ◄────────────────── [ Dynamic Re-Routing ]
(Vehicles & Volunteers)            (Curved OSM Streets)                  (Invalidate & Detour)
           │                               │
           ▼                               ▼
[ Deterministic Safety Engine (8 Rules) ] ─┴─► [ Volunteer Field App (Offline-First) ]
           │                                                 │
           ▼                                                 ▼
[ Command Centre Dashboard (WebSockets) ] ◄────── [ Sync Journal & Audit Ledger ]
```

---

## 3. Technology Stack

- **Frontend:** React 19, Vite 8, React Router 7, Leaflet & React-Leaflet (ArcGIS World Imagery satellite tiles), Axios, Lucide Icons, `oxlint`, Dark Command-Centre Theme.
- **Backend:** Python (3.10+ / 3.12), FastAPI, Uvicorn, Pydantic v2, SQLAlchemy ORM (13 relational tables on SQLite locally, PostgreSQL supported via `psycopg2-binary`), WebSockets (`/ws`), NetworkX.
- **AI & Computer Vision:** Ultralytics YOLOv8 (`yolov8n.pt`, PyTorch, Pillow) and Google GenAI (`gemini-3.5-flash-lite` with `LocalRuleBasedProvider` deterministic fallback).
- **Live Geospatial & Public Telemetry APIs:** OpenStreetMap via OSRM, Photon, Nominatim, Open-Meteo + GloFAS River Flood API, USGS Earthquakes GeoJSON, and GDACS Alerts.
- **Resilience & Traceability:** Offline queue (`localStorage`), logical timestamps, safety conflict detection, and immutable `AuditRecord` logging.
- **Deployment & Cross-Platform Launch:** macOS (`run_backend.sh`, `run_frontend.sh`), Microsoft Windows (`run_backend.bat`, `run_frontend.bat`), Docker & Docker Compose.

---

## 4. Repository Structure

```
disaster/
│
├── backend/
│   ├── app/
│   │   ├── main.py                        # FastAPI entrypoint, migrations, 17 routers & /ws
│   │   ├── api/                           # REST API route handlers
│   │   │   ├── ai_incidents.py            # AI Coordinator chat, analyze, confirm
│   │   │   ├── live_data.py               # Region bootstrap, external feed sync, clean reset
│   │   │   ├── disasters.py               # Disaster incident lifecycle
│   │   │   ├── hazards.py                 # Hazard confirmation & rejection
│   │   │   ├── detection.py               # YOLOv8 upload & sample inference
│   │   │   ├── roads.py                   # Road graph segments & status overrides
│   │   │   ├── missions.py                # Relief mission management
│   │   │   ├── routes.py                  # Route generation & recalculation
│   │   │   ├── volunteers.py              # Field personnel roster
│   │   │   ├── vehicles.py                # Fleet management
│   │   │   ├── supplies.py                # Depot inventory
│   │   │   ├── coordination.py            # MARL recommendation & dispatch
│   │   │   ├── alerts.py                  # High-priority alert dispatch
│   │   │   ├── sync.py                    # Edge offline synchronization
│   │   │   ├── analytics.py               # Live operational metrics
│   │   │   ├── evaluation.py              # IEEE experimental benchmarks
│   │   │   └── audit.py                   # Immutable operational ledger
│   │   ├── models/models.py               # 13 SQLAlchemy ORM tables
│   │   ├── schemas/schemas.py             # Pydantic request/response schemas
│   │   ├── services/                      # live_data_service, geocoding_service, safety_engine,
│   │   │                                  # population_engine, resource_engine, question_engine,
│   │   │                                  # volunteer_routing, audit_service, ws_manager
│   │   ├── ai/                            # YOLOv8 detector, vision_eval & Gemini/rule providers
│   │   ├── routing/                       # RoadNetworkGraph, RoutingEngine & DynamicReroutingService
│   │   ├── marl/                          # MultiAgentEnv & MARLCoordinationService
│   │   ├── sync/                          # Offline sync journal & conflict resolver
│   │   └── database/database.py           # Engine, session setup & migrations
│   ├── .env.example
│   ├── requirements.txt
│   └── tests/
│       ├── test_backend.py                # Core & Section 44 tests
│       ├── test_ai_incident_coordinator.py# 21 AI Coordinator scenarios
│       ├── test_conversational_coordinator.py # Guided multi-turn coordinator tests
│       ├── test_live_e2e.py               # 10-step live server/browser/WebSocket verification
│       └── run_tests.py                   # Isolated test suite runner (33 checks)
│
├── frontend/
│   ├── src/
│   │   ├── components/DisasterMap.jsx     # Interactive Leaflet satellite & OSM route map
│   │   ├── layouts/DashboardLayout.jsx    # Sidebar, topbar city/weather bar & WebSocket listener
│   │   ├── pages/                         # 18 operational screens (Dashboard, Coordinator, Map,
│   │   │                                  # Disasters, Hazards, Missions, Routes, Coordination,
│   │   │                                  # Volunteers, Vehicles, Supplies, Detection, Alerts,
│   │   │                                  # Sync, Analytics, Audit, Field App, Settings)
│   │   ├── services/api.js                # Axios client & offline sync queue
│   │   ├── App.jsx                        # React Router configuration
│   │   └── index.css                      # Command-centre dark operations theme
│   └── package.json
│
├── ml/
│   ├── models/yolov8n.pt                  # YOLOv8 weights
│   └── datasets/samples/                  # Field sample images for quick testing
│
├── run_backend.sh / run_frontend.sh       # One-click macOS launch scripts
├── run_backend.bat / run_frontend.bat     # One-click Microsoft Windows batch launchers
├── docker-compose.yml / Dockerfile.*      # Containerized deployment
├── walkthrough_demo.mp4                   # Captioned live system walkthrough video
├── Team_Presentation_Scripts.pdf          # Viva / review presentation scripts
├── .env.example
└── README.md
```

---

## 5. Mathematical Formulations (From the IEEE Paper)

### A. Hazard-Aware Route Cost
In accordance with IEEE Section III-D, the traversal cost of road segment $e \in E$ is computed as:

$$\text{RouteCost}(e) = w_d \cdot \text{distance}(e) + w_t \cdot \text{travel\_time}(e) + w_r \cdot \text{risk}(e)$$

- **Blocked Segments:** If $\text{availability}(e) \in \{\text{BLOCKED}, \text{FLOODED}, \text{CLOSED}, \text{UNSAFE}, \text{IMPASSABLE}\}$, $\text{RouteCost}(e) = \infty$.
- **Risky Segments:** If $\text{availability}(e) \in \{\text{RISKY}, \text{WARNING}\}$, a hazard risk multiplier penalty is applied.

### B. Cooperative MARL Reward Formulation
In accordance with IEEE Section III-E & IV-C, the multi-agent cooperative policy optimizes:

$$R = w_{\text{time}} R_{\text{time}} + w_{\text{safety}} R_{\text{safety}} + w_{\text{utilization}} R_{\text{utilization}} + w_{\text{completion}} R_{\text{completion}}$$

- $R_{\text{safety}}$: Penalizes approaching hazard zones; rewards safe path traversal.
- $R_{\text{utilization}}$: Aligns vehicle tonnage capacity to mission payload demand.
- **Safety Action Masking:** Deterministic safety checks reject infeasible assignments before dispatch.

---

## 6. Deterministic Safety Rule Engine (8 Core Rules)

As established in IEEE Section IV-D, automated recommendations cannot override physical safety constraints:

1. **Rule 1 (Road Passability):** Path cannot traverse any `BLOCKED` road segment.
2. **Rule 2 (Zone Safety Threshold):** Road segment risk score cannot exceed `0.85`.
3. **Rule 3 (Cargo Payload Compatibility):** Total demanded cargo weight cannot exceed vehicle rated capacity (`capacity_tonnes`).
4. **Rule 4 (Mission Urgency):** `CRITICAL` priority missions must have an assigned emergency vehicle.
5. **Rule 5 (Vehicle Operational Availability):** Assigned vehicle must be operational (warnings raised if `fuel_level < 20%`).
6. **Rule 6 (Volunteer Qualification & State):** Assigned personnel must exist and not be `OFFLINE`.
7. **Rule 7 (Topological Reachability):** Valid connected path must exist between origin and destination.
8. **Rule 8 (Depot Inventory Verification):** Warehouse stock must satisfy requested relief supplies.

---

## 7. Step-by-Step Installation & Local Execution (macOS & Microsoft Windows)

### Prerequisites (Both Systems)
- **Python 3.10+** (tested on Python 3.12)
- **Node.js 18+ & npm**
- **Internet Access** (optional, required for loading live OSM streets, Open-Meteo, USGS/GDACS feeds, and Gemini API; offline fallback works locally without internet)

---

### Option A: macOS Setup & Launch (Parvathi's System)

#### 1. Quick Launch (Recommended)
Open **two Terminal windows** inside the project folder (`/Users/parvathi/Downloads/project_file/disaster`):

- **Terminal 1 (Backend):**
  ```bash
  chmod +x run_backend.sh run_frontend.sh
  ./run_backend.sh
  ```
- **Terminal 2 (Frontend):**
  ```bash
  ./run_frontend.sh
  ```
The scripts automatically copy `.env.example` / `backend/.env.example`, create `frontend/.env`, install missing Python/npm dependencies, and fix macOS executable permissions inside `frontend/node_modules/.bin`.

#### 2. Manual Terminal Commands (macOS)
- **Backend:**
  ```bash
  cd ~/Downloads/project_file/disaster
  cp -n backend/.env.example backend/.env 2>/dev/null || true
  python3 -m pip install -r backend/requirements.txt
  python3 -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- **Frontend:**
  ```bash
  cd ~/Downloads/project_file/disaster/frontend
  npm install
  chmod +x node_modules/.bin/*
  npm run dev
  ```

---

### Option B: Microsoft Windows Setup & Launch

#### 1. Quick Launch (Recommended)
Double-click **`run_backend.bat`** and **`run_frontend.bat`** in the project root folder (or run them in two separate Command Prompt / PowerShell windows):
- `run_backend.bat` auto-creates `.env` / `backend\.env`, installs `backend\requirements.txt` if `uvicorn` is missing, and starts FastAPI on `127.0.0.1:8000`.
- `run_frontend.bat` auto-creates `frontend\.env`, runs `npm install` if `node_modules` is missing, and starts Vite on `localhost:5173`.

#### 2. Manual Command Prompt / PowerShell Commands (Windows)
- **Terminal 1 (Backend):**
  ```bat
  cd C:\Users\Parvathi\OneDrive\Desktop\disaster
  if not exist backend\.env copy backend\.env.example backend\.env
  python -m pip install -r backend\requirements.txt
  python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- **Terminal 2 (Frontend):**
  ```bat
  cd C:\Users\Parvathi\OneDrive\Desktop\disaster\frontend
  npm install
  npm run dev
  ```

---

### Accessing the Application & Environment Setup
- **Command Centre Web UI:** [http://localhost:5173](http://localhost:5173)
- **Interactive API Docs (Swagger):** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **AI Key Configuration (Optional):** Edit `backend/.env` and set `LLM_API_KEY=<your-gemini-key>`, `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`. Even without an API key, the AI Coordinator automatically uses `LocalRuleBasedProvider`.

---

## 8. Docker Deployment

To launch the containerized stack with PostgreSQL:

```bash
docker compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- PostgreSQL: `localhost:5432`

---

## 9. Running Automated & Live Tests

### A. Isolated Unit & Integration Suite (`33` Checks)
Runs against a temporary SQLite test database (`DISASTER_TEST_DB`) so live operational data is preserved:
```bash
python3 -m backend.tests.run_tests   # use `python` on Windows
```
Covers Health, Disaster CRUD, Road Routing, 8-Rule Safety Engine, MARL Coordination, Offline Sync, Section 44 End-to-End Scenario (22 steps), `21` AI Coordinator tests, and `5` Conversational Coordinator tests (`33 PASSED, 0 FAILED`).

### B. Live End-to-End Verification (`10` Checks)
With both backend (`127.0.0.1:8000`) and frontend (`127.0.0.1:5173`) servers running:
```bash
python3 -m backend.tests.test_live_e2e
```
Verifies live health, WebSockets, dynamic OSM bootstrap (`Chennai` & `Coimbatore` + USGS/GDACS/Open-Meteo), YOLOv8 inference, hazard confirmation -> dynamic rerouting, MARL + Safety dispatch, live Gemini Coordinator flow, and Analytics/Audit.

### C. Frontend Lint & Production Build
```bash
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## 10. Walkthrough of the End-to-End Scenario

1. **Dynamic Region Setup:** Load any city (default: Coimbatore, Tamil Nadu, India) from the topbar to import curved OpenStreetMap streets, local hospitals/stations, and live Open-Meteo / USGS / GDACS telemetry.
2. **Disaster Intake:** Operator reports an emergency in **AI Incident Coordinator** (`/coordinator`) -> system maps the affected polygon, detects inventory shortages, and waits for human confirmation.
3. **AI Hazard Perception:** Upload a field photo or run a bundled sample in **AI Hazard Detection** (`/detection`) -> YOLOv8 detects hazards (`flood_water`, `debris`, `blocked_road`, etc.) and stages an `UNCONFIRMED` `HazardEvent`.
4. **Human Authorization & Dynamic Re-Routing:** Operator clicks **Confirm** in **Hazards** (`/hazards`) -> affected road turns `BLOCKED` -> active traversing routes become `INVALIDATED` -> **Routing** (`/routes`) computes a safe curved detour with $\Delta \text{ETA}$ and $\Delta \text{distance}$.
5. **Safe MARL Dispatch & Offline Field Sync:** **MARL Coordination** (`/coordination`) pairs vehicle + volunteer team -> **Safety Engine** validates all `8` rules -> **Volunteer Field App** (`/field`) executes mission and reconciles offline queue via **Synchronization** (`/sync`), logged permanently in **Audit Ledger** (`/audit`).

---

## 11. Operational Data & Clean-Reset Policy

- **Real Geospatial & Feed Sources:** Streets, coordinates, hubs, weather, river discharge, earthquakes, and global alerts come from live OpenStreetMap/OSRM, Photon/Nominatim, Open-Meteo, USGS, and GDACS endpoints.
- **On-Demand Operational Scenario & Clean Reset:** Bootstrapping a city can populate a ready-to-test operational scenario (depots, vehicles, volunteers, active flood sector, pending hazard) for live evaluation, while **Settings -> Reset to Clean Empty State** wipes all rows back to zero so teams can test from a completely blank state.
- **No Fabricated Metrics or Fake Vision Results:** Evaluation benchmarks compute strictly from live database records, YOLOv8 runs real inference (`ml/models/yolov8n.pt`), and human operators hold final confirmation authority.
