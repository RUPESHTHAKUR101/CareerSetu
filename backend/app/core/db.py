"""Engine and session. Synchronous SQLAlchemy 2.0 on psycopg 3; FastAPI runs sync routes in its threadpool."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .text import nfc_normalize_instance

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@event.listens_for(Session, "before_flush")
def _nfc_before_flush(session: Session, _ctx, _instances) -> None:
    """Every text field is NFC-normalised before INSERT/UPDATE (spec 10.1)."""
    for obj in list(session.new) + list(session.dirty):
        nfc_normalize_instance(obj)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
