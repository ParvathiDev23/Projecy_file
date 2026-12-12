# AI-Based Disaster Relief and Autonomous Routing System

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18+-61DAFB?logo=react&logoColor=black)](https://reactjs.org/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-00ffff?logo=ultralytics)](https://ultralytics.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An end-to-end emergency logistics decision-support and autonomous routing platform built in strict adherence to the IEEE research paper:

> **"AI-BASED DISASTER RELIEF AND AUTONOMOUS ROUTING SYSTEM"**  
> *Dr. Baskaran K R, Supritha Seenivasan, Sumitha B.K, Parvathi V, Rajeshwari S*  
> *Department of Information Technology, Hindusthan College of Engineering and Technology, Coimbatore, Tamil Nadu, India.*

---

## 1. Abstract & System Philosophy

Natural disasters such as floods, cyclones, landslides, and earthquakes rapidly invalidate transportation routes and disable communications infrastructure. Conventional emergency response relies on manual reports and centralized static dispatch, causing critical delays. 

This platform connects:
1. **Edge Computer Vision (YOLOv8):** Real-time recognition of flood water, road blockages, fallen trees, and debris.
2. **Perception-to-State Decoupling:** AI detections are transformed into structured `HazardEvent`s before influencing routing decisions.
3. **Hazard-Aware Road Network Graph $G=(V,E)$:** Risk-aware Dijkstra and A* pathfinding.
4. **Dynamic Re-Routing:** Instantaneous detection of compromised segments, route invalidation, alternative path planning, and delta analytics ($\Delta \text{ETA}$, $\Delta \text{distance}$, $\Delta \text{risk}$).
5. **Multi-Agent Reinforcement Learning (MARL):** Ray RLlib MultiAgentEnv architecture coupling heterogeneous vehicles (Trucks, Ambulances, Drones, Vans) and volunteer teams.
6. **Deterministic Safety Rule Engine:** 8 non-negotiable physical constraints enforcing zero blocked segment violations.
7. **Offline-First Synchronization:** Append-oriented edge journals and logical timestamp conflict resolution.
8. **Human-in-the-Loop Authority:** Operators maintain total override ability, logged in immutable audit records.

---

## 2. System Architecture

```
[ Field Cameras / Drones ]
           │
           ▼
[ YOLOv8 Object Detection ] ──► [ HazardEvent Intake ] ──► [ Human Confirmation ]
                                                                   │
                                                                   ▼
[ Disaster & Mission Setup ] ──► [ Road Graph G=(V,E) ] ──► [ Road State (BLOCKED) ]
           │                                                       │
           ▼                                                       ▼
[ MARL Resource Coordination ] ──► [ Routing Engine ] ◄── [ Dynamic Re-Routing ]
(Vehicles & Volunteers)            (Risk-Aware Cost)        (Invalidate & Replank)
           │                               │
           ▼                               ▼
[ Deterministic Safety Engine (8 Rules) ] ─┴─► [ Field Volunteer App (Offline-First) ]
           │                                                 │
           ▼                                                 ▼
[ Command Centre Dashboard ] ◄──────────────────── [ Sync Journal Reconciliation ]
```

---

## 3. Technology Stack

- **Frontend:** React.js (Vite), React Router, Leaflet, OpenStreetMap, Lucide Icons, Custom Command-Centre Dark Operations Theme.
- **Backend:** Python, FastAPI, Pydantic v2 validation, SQLAlchemy ORM (SQLite local fallback, PostgreSQL production support), WebSockets, NetworkX.
- **Edge AI:** Ultralytics YOLOv8 (`flood_water`, `debris`, `blocked_road`, `damaged_structure`, `fallen_tree`).
- **Routing Engine:** Dijkstra & A* on directed graphs with risk-penalty formulation.
- **MARL:** Ray RLlib MultiAgentEnv specification with cooperative reward structure.
- **Resilience:** Offline local queue (`localStorage`), logical timestamps, conflict resolution engine.
- **Deployment:** Docker, Docker Compose, Nginx.

---

## 4. Repository Structure

```
disaster/
│
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI application entrypoint & WebSockets
│   │   ├── api/                     # REST API route handlers
│   │   │   ├── disasters.py         # Disaster incident lifecycle
│   │   │   ├── hazards.py           # Hazard confirmation & rejection
│   │   │   ├── detection.py         # YOLOv8 upload & inference
│   │   │   ├── roads.py             # Road graph segments & status overrides
│   │   │   ├── missions.py          # Relief mission management
│   │   │   ├── routes.py            # Route generation & recalculation
│   │   │   ├── volunteers.py        # Field personnel roster
│   │   │   ├── vehicles.py          # Fleet management
│   │   │   ├── supplies.py          # Depot inventory
│   │   │   ├── coordination.py      # MARL recommendation & simulation
│   │   │   ├── alerts.py            # High-priority alert dispatch
│   │   │   ├── sync.py              # Edge offline synchronization
│   │   │   ├── analytics.py         # Operational metrics
│   │   │   ├── evaluation.py        # IEEE experimental benchmarks
│   │   │   └── audit.py             # Immutable operational ledger
│   │   ├── models/                  # SQLAlchemy ORM entities
│   │   ├── schemas/                 # Pydantic v2 request/response schemas
│   │   ├── services/                # Safety engine & audit logger
│   │   ├── ai/                      # YOLOv8 detector & vision evaluation
│   │   ├── routing/                 # RoadNetworkGraph & DynamicReroutingService
│   │   ├── marl/                    # MultiAgentEnv & cooperative simulation
│   │   ├── sync/                    # Edge journal & conflict resolver
│   │   └── database/                # Database engine & session setup
│   ├── requirements.txt
│   └── tests/
│       ├── test_backend.py          # Unit & integration test suite
│       └── run_tests.py             # Standalone test runner
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   └── DisasterMap.jsx      # Leaflet interactive map
│   │   ├── layouts/
│   │   │   └── DashboardLayout.jsx  # Navigation & live status topbar
│   │   ├── pages/                   # 15 complete operational views
│   │   ├── services/
│   │   │   └── api.js               # Axios client & offline queue manager
│   │   ├── App.jsx                  # React Router configuration
│   │   └── index.css                # Command-centre dark theme stylesheet
│   └── package.json
│
├── ml/
│   ├── models/                      # YOLOv8 weights (yolov8n.pt)
│   └── datasets/samples/            # Field test images
│
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.frontend
├── .env.example
└── README.md
```

---

## 5. Mathematical Formulations (From the IEEE Paper)

### A. Hazard-Aware Route Cost
In accordance with IEEE Section III-D, the traversal cost of road segment $e \in E$ is computed as:

$$\text{RouteCost}(e) = w_d \cdot \text{distance}(e) + w_t \cdot \text{travel\_time}(e) + w_r \cdot \text{risk}(e)$$

- **Blocked Segments:** If $\text{availability}(e) = \text{BLOCKED}$, $\text{RouteCost}(e) = \infty$.
- **Risky Segments:** If $\text{availability}(e) = \text{RISKY}$, a risk multiplier penalty is applied.

### B. Cooperative MARL Reward Formulation
In accordance with IEEE Section III-E & IV-C, the multi-agent cooperative policy optimizes:

$$R = w_{\text{time}} R_{\text{time}} + w_{\text{safety}} R_{\text{safety}} + w_{\text{utilization}} R_{\text{utilization}} + w_{\text{completion}} R_{\text{completion}}$$

- $R_{\text{safety}}$: Strong penalty for approaching hazard zones; reward for safe delivery.
- $R_{\text{utilization}}$: Resource-to-demand payload alignment.
- **Safety Action Masking:** Infeasible or unsafe actions are masked out before reaching the policy.

---

## 6. Deterministic Safety Rule Engine (8 Core Rules)

As established in IEEE Section IV-D, automated recommendations cannot override physical safety constraints:

1. **Rule 1 (Road Passability):** Path cannot traverse any `BLOCKED` road segment.
2. **Rule 2 (Zone Safety Threshold):** Road segment risk score cannot exceed operational ceiling (0.85).
3. **Rule 3 (Cargo Payload Compatibility):** Total demanded cargo weight cannot exceed vehicle rated capacity.
4. **Rule 4 (Mission Urgency):** `CRITICAL` priority missions must have an assigned emergency response vehicle.
5. **Rule 5 (Vehicle Operational Availability):** Assigned vehicle must be in `AVAILABLE` state with adequate fuel (>20%).
6. **Rule 6 (Volunteer Qualification & State):** Assigned personnel must not be `OFFLINE` or invalid.
7. **Rule 7 (Topological Reachability):** Valid network path must exist between origin and destination.
8. **Rule 8 (Depot Inventory Verification):** Warehouse stock must satisfy requested relief supplies.

---

## 7. Step-by-Step Installation & Local Execution

### Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Node.js 18+ & npm

### Backend Setup
1. Navigate to the project root:
   ```bash
   cd c:\Users\RAHUL\OneDrive\Desktop\disaster
   ```
2. Install Python dependencies:
   ```bash
   python -m pip install -r backend/requirements.txt
   ```
3. Run the backend server:
   ```bash
   python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
4. Access interactive Swagger API documentation at:
   [http://localhost:8000/docs](http://localhost:8000/docs)

### Frontend Setup
1. Open a new terminal in the `frontend` folder:
   ```bash
   cd c:\Users\RAHUL\OneDrive\Desktop\disaster\frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Start the development server:
   ```bash
   npm run dev
   ```
4. Open the Command Centre in your browser:
   [http://localhost:5173](http://localhost:5173)

---

## 8. Docker Deployment

To launch the full containerized environment with PostgreSQL:

```bash
docker compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- PostgreSQL: `localhost:5432`

---

## 9. Running Automated Tests

Run the complete test suite verifying all 7 core modules and the Section 44 End-to-End scenario:

```bash
python -m backend.tests.run_tests
```

Expected output:
```
==================================================
RUNNING DISASTER RELIEF SYSTEM BACKEND TEST SUITE
==================================================
  [PASS] Health Check
  [PASS] Disaster CRUD
  [PASS] Road Network & Routing
  [PASS] Safety Rule Engine (8 Rules)
  [PASS] MARL Resource Coordination
  [PASS] Offline Synchronization
  [PASS] Section 44 End-to-End Scenario (22 steps)
==================================================
RESULTS: 7 PASSED, 0 FAILED
==================================================
```

---

## 10. Walkthrough of the Section 44 End-to-End Scenario

1. **Disaster Registration:** Admin registers a `CRITICAL` Flood event in Coimbatore basin.
2. **Mission Deployment:** Admin creates mission demanding Water, Food, and Medicine.
3. **Resource Assignment:** Logistics vehicle and field volunteers are assigned; initial route is calculated via road segment `R-102`.
4. **AI Hazard Perception:** A field image is uploaded; YOLOv8 detects a `blocked_road` hazard.
5. **Human Authorization:** Administrator reviews the detection and clicks **Confirm & Block Road**.
6. **Network Impact:** Road segment `R-102` becomes `BLOCKED`.
7. **Dynamic Re-Routing:** The active mission route traversing `R-102` is flagged as `INVALIDATED`.
8. **Alternative Path Generated:** Routing engine computes a safe alternative via arterial `R-107`, reporting $\Delta \text{ETA}$ and $\Delta \text{distance}$.
9. **Dispatch Alert:** High-priority notification is broadcast across the dashboard.
10. **Field Synchronization:** Volunteer terminal receives updated safe route.
11. **Audit Ledger:** Every state transition is recorded in `AuditRecord`.

---

## 11. Policy on AI and Operational Data

In strict adherence to the project standards and IEEE research architecture:
- **Zero Preloaded / Mock Data:** The application launches in a completely clean production state (database tables and schema only; 0 preloaded rows).
- **No Fabricated Metrics:** System metrics are derived strictly from active database events. If insufficient data exists, the system displays `"No evaluation data available yet."`
- **Real YOLOv8 Inference Only:** Computer vision detections are generated only via real image uploads through the active Ultralytics YOLOv8 inference model.
- **Deterministic Human-in-the-Loop Authority:** AI proposes candidate hazard alerts and routing recommendations; emergency incident commanders maintain ultimate verification authority.
