import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Anchor to the disaster workspace root so disaster_relief.db is always found correctly
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DB_FILE = WORKSPACE_ROOT / "disaster_relief.db"
DEFAULT_DB_URL = f"sqlite:///{DEFAULT_DB_FILE.as_posix()}"

TEST_DB_OVERRIDE = os.getenv("DISASTER_TEST_DB")
DATABASE_URL = TEST_DB_OVERRIDE if TEST_DB_OVERRIDE else os.getenv("DATABASE_URL", DEFAULT_DB_URL)

# SQLite needs check_same_thread=False for multi-threaded FastAPI workers
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,
    future=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def run_migrations():
    """Ensures newly added columns exist in existing database schemas."""
    try:
        from sqlalchemy import text, inspect
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        if "disaster_events" in tables:
            columns = [c["name"] for c in inspector.get_columns("disaster_events")]
            with engine.connect() as conn:
                if "affected_area_km2" not in columns:
                    conn.execute(text("ALTER TABLE disaster_events ADD COLUMN affected_area_km2 FLOAT DEFAULT 0.0"))
                if "affected_polygon" not in columns:
                    conn.execute(text("ALTER TABLE disaster_events ADD COLUMN affected_polygon TEXT DEFAULT '[]'"))
                if "reported_population" not in columns:
                    conn.execute(text("ALTER TABLE disaster_events ADD COLUMN reported_population INTEGER DEFAULT 0"))
                if "estimated_population" not in columns:
                    conn.execute(text("ALTER TABLE disaster_events ADD COLUMN estimated_population INTEGER DEFAULT 0"))
                conn.commit()
        if "road_segments" in tables:
            road_cols = [c["name"] for c in inspector.get_columns("road_segments")]
            if "geometry" not in road_cols:
                with engine.connect() as conn:
                    conn.execute(text("ALTER TABLE road_segments ADD COLUMN geometry TEXT DEFAULT '[]'"))
                    conn.commit()
    except Exception as e:
        print(f"Database migration notice: {e}")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
