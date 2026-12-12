import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Ensure disaster project root and backend dir are always in sys.path
_current_file = Path(__file__).resolve()
_backend_dir = _current_file.parent.parent   # .../backend
_root_dir = _backend_dir.parent              # .../disaster

for _p in [str(_root_dir), str(_backend_dir)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Load environment configuration: prioritize backend/.env, then root .env
_backend_env = _backend_dir / ".env"
_root_env = _root_dir / ".env"
if _backend_env.exists():
    load_dotenv(_backend_env, override=True)
if _root_env.exists():
    load_dotenv(_root_env, override=False)

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from backend.app.database.database import engine, Base, run_migrations

# Import all API routers
from backend.app.api.disasters import router as disasters_router
from backend.app.api.hazards import router as hazards_router
from backend.app.api.detection import router as detection_router
from backend.app.api.roads import router as roads_router
from backend.app.api.missions import router as missions_router
from backend.app.api.routes import router as routes_router
from backend.app.api.volunteers import router as volunteers_router
from backend.app.api.vehicles import router as vehicles_router
from backend.app.api.supplies import router as supplies_router
from backend.app.api.coordination import router as coordination_router
from backend.app.api.alerts import router as alerts_router
from backend.app.api.sync import router as sync_router
from backend.app.api.analytics import router as analytics_router
from backend.app.api.evaluation import router as evaluation_router
from backend.app.api.audit import router as audit_router
from backend.app.api.ai_incidents import router as ai_incidents_router

# Create database schema and tables only (Zero preloaded/seed/dummy records)
Base.metadata.create_all(bind=engine)
run_migrations()

# Ensure static directories exist
STATIC_DIR = _root_dir / "static"
os.makedirs(STATIC_DIR / "uploads", exist_ok=True)
os.makedirs(STATIC_DIR / "detections", exist_ok=True)

app = FastAPI(
    title="AI-Based Disaster Relief and Autonomous Routing System",
    description="AI-powered disaster relief, hazard detection, dynamic routing, resource coordination and emergency mission management system.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

@app.on_event("startup")
def startup_configuration_validation():
    """Startup validation for AI Incident Coordinator configuration without exposing secrets."""
    from backend.app.ai.providers import reload_backend_env
    reload_backend_env()
    raw_key = os.getenv("LLM_API_KEY") or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    key_configured = bool(raw_key.strip() and raw_key.strip() not in ["YOUR_API_KEY", "your_api_key"])
    provider = os.getenv("LLM_PROVIDER", "").strip()
    provider_configured = bool(provider)
    model = os.getenv("LLM_MODEL", "").strip()
    model_configured = bool(model)

    sys.stdout.write("\n" + "=" * 62 + "\n")
    sys.stdout.write(" AI Emergency Incident Coordinator - Startup Config Check\n")
    sys.stdout.write("=" * 62 + "\n")
    sys.stdout.write(f" API key configured:  {'YES' if key_configured else 'NO'}\n")
    sys.stdout.write(f" Provider configured: {'YES' if provider_configured else 'NO'} ({provider if provider_configured else 'none'})\n")
    sys.stdout.write(f" Model configured:    {'YES' if model_configured else 'NO'} ({model if model_configured else 'none'})\n")
    sys.stdout.write("=" * 62 + "\n\n")
    sys.stdout.flush()

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/", tags=["Root"])
def root():
    return {
        "system": "AI-Based Disaster Relief and Autonomous Routing System",
        "status": "online",
        "docs_url": "/docs"
    }

# Mount static files for detection and uploads
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include Routers (No demo router)
app.include_router(disasters_router)
app.include_router(hazards_router)
app.include_router(detection_router)
app.include_router(roads_router)
app.include_router(missions_router)
app.include_router(routes_router)
app.include_router(volunteers_router)
app.include_router(vehicles_router)
app.include_router(supplies_router)
app.include_router(coordination_router)
app.include_router(alerts_router)
app.include_router(sync_router)
app.include_router(analytics_router)
app.include_router(evaluation_router)
app.include_router(audit_router)
app.include_router(ai_incidents_router)

# WebSocket Connection Manager for Live Dispatch
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "PONG", "payload": data})
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "online",
        "service": "AI-Based Disaster Relief and Autonomous Routing Platform",
        "version": "1.0.0",
        "architecture": "IEEE Decision-Support Edge-Cloud Framework"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)
