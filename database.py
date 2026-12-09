from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import settings

is_sqlite = settings.DATABASE_URL.startswith("sqlite")

connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_database_mode() -> dict:
    if is_sqlite:
        return {
            "engine": "SQLite (Local Development Fallback)",
            "postgis_enabled": False,
            "geospatial_engine": "Uber H3 (k-ring neighbor lookup) + Haversine GPS distance",
            "note": "PostgreSQL/PostGIS is not configured in this local environment; using documented SQLite local database (medigrid_local.db).",
        }
    return {
        "engine": "PostgreSQL + PostGIS",
        "postgis_enabled": True,
        "geospatial_engine": "PostGIS ST_DWithin/ST_Distance + Uber H3",
        "note": "Connected to configured PostgreSQL database.",
    }
