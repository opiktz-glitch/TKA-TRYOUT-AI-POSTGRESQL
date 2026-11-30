from datetime import datetime, timezone

from config import DATABASE_URL, DEMO_DATABASE_URL
from demo_access import request_has_demo_token
from fastapi import HTTPException, Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker


def utc_now() -> datetime:
    """Return the current UTC time as a naive datetime for timestamp columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


engine = create_engine(DATABASE_URL, pool_pre_ping=True)
demo_engine = (
    create_engine(DEMO_DATABASE_URL, pool_pre_ping=True)
    if DEMO_DATABASE_URL
    else None
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)
DemoSessionLocal = (
    sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=demo_engine,
    )
    if demo_engine is not None
    else None
)

Base = declarative_base()


def _session_for_request(request: Request):
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and request_has_demo_token(token):
        if DemoSessionLocal is None:
            raise HTTPException(
                status_code=503,
                detail="Akses demo belum dikonfigurasi.",
            )
        return DemoSessionLocal(), True
    return SessionLocal(), False


def get_primary_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db(request: Request):
    db, is_demo = _session_for_request(request)
    try:
        if is_demo:
            db.execute(text("SET TRANSACTION READ ONLY"))
        yield db
    finally:
        db.close()
