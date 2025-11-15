import datetime
from pathlib import Path
from typing import Callable, List, Tuple

from sqlalchemy import text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
STORAGE_ROOT = BASE_DIR / "storage"
STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
DB_PATH = STORAGE_ROOT / "app.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class MigrationManager:
    def __init__(self, engine, migrations: List[Tuple[str, Callable]]):
        self.engine = engine
        self.migrations = migrations
        self.table_name = "schema_migrations"

    def _ensure_table(self):
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    CREATE TABLE IF NOT EXISTS {self.table_name} (
                        name TEXT PRIMARY KEY,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
            )

    def _applied(self) -> set:
        with self.engine.begin() as conn:
            rows = conn.execute(text(f"SELECT name FROM {self.table_name}")).all()
        return {row[0] for row in rows}

    def _mark_applied(self, name: str):
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"INSERT INTO {self.table_name} (name, applied_at) VALUES (:name, :applied_at)"
                ),
                {"name": name, "applied_at": datetime.datetime.utcnow().isoformat()},
            )

    def apply(self):
        self._ensure_table()
        applied = self._applied()
        for name, fn in self.migrations:
            if name in applied:
                continue
            fn(self.engine)
            self._mark_applied(name)


def _initial_migration(engine):
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


MIGRATIONS = [
    ("0001_initial", _initial_migration),
]


def run_migrations():
    MigrationManager(engine, MIGRATIONS).apply()