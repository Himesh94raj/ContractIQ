"""Shared models for SQLite development and Postgres/pgvector deployments."""

import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    text,
)
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("DATA_DIR", str(ROOT / "data"))).resolve()
DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
URL = (
    os.getenv("DATABASE_URL", f"sqlite:///{DATA}/contracts.sqlite3")
    .replace("postgres://", "postgresql+psycopg://")
    .replace("postgresql://", "postgresql+psycopg://")
)
PG = URL.startswith("postgresql")
engine = create_engine(
    URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 12, "prepare_threshold": None}
    if PG
    else {"check_same_thread": False, "timeout": 30},
)
if not PG:

    @event.listens_for(engine, "connect")
    def _sqlite(db, _):
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def uid():
    return uuid4().hex


def now():
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=uid)
    email = Column(String, unique=True)
    password = Column(String)
    name = Column(String, default="Guest")
    nonce = Column(String, default=uid)
    created = Column(DateTime, default=now)


class Contract(Base):
    __tablename__ = "contracts"
    id = Column(String, primary_key=True, default=uid)
    owner = Column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    family = Column(String, default=uid, nullable=False)
    version = Column(Integer, default=1)
    title = Column(String, nullable=False)
    party = Column(String, default="")
    expiry = Column(String, default="")
    filename = Column(String)
    sample = Column(Integer)
    checksum = Column(String)
    pages = Column(Integer, default=0)
    size = Column(Integer, default=0)
    state = Column(String, default="queued")
    error = Column(String, default="")
    encoder = Column(String)
    created = Column(DateTime, default=now)
    updated = Column(DateTime, default=now, onupdate=now)
    __table_args__ = (UniqueConstraint("owner", "family", "version"),)


class Chunk(Base):
    __tablename__ = "chunks"
    id = Column(String, primary_key=True, default=uid)
    doc = Column(ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    position = Column(Integer)
    page = Column(Integer)
    clause = Column(String)
    heading = Column(String)
    body = Column(Text)
    box = Column(JSON)
    embedding = Column(Vector(384) if PG else JSON)
    __table_args__ = (UniqueConstraint("doc", "position"),)


class Review(Base):
    __tablename__ = "reviews"
    id = Column(String, primary_key=True, default=uid)
    owner = Column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question = Column(String)
    payload = Column(JSON)
    duration_ms = Column(Float)
    created = Column(DateTime, default=now)


class ReviewSource(Base):
    __tablename__ = "review_sources"
    review = Column(ForeignKey("reviews.id", ondelete="CASCADE"), primary_key=True)
    doc = Column(ForeignKey("contracts.id", ondelete="CASCADE"), primary_key=True)


def setup():
    with engine.begin() as c:
        if PG:
            c.execute(text("SELECT pg_advisory_xact_lock(6722070)"))
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(c)
        if PG:
            c.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS chunk_words ON chunks USING gin(to_tsvector('english', heading || ' ' || body))"
                )
            )


def session():
    with Session() as db:
        yield db
