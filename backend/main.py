"""Same-origin API and static SPA. Run with uvicorn backend.main:app."""

import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date, timedelta
from threading import Lock
from typing import Annotated
from urllib.parse import quote

import jwt
from fastapi import Depends, FastAPI, Form, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import jobs, storage
from .answer import respond
from .chat import answer_excerpt, contextualize
from .db import (
    DATA,
    PG,
    ROOT,
    Contract,
    Review,
    ReviewSource,
    User,
    now,
    session,
    setup,
    uid,
)
from .limits import DEMO, HOSTED, MAX_MB, MAX_PAGES, MAX_SCANS, MAX_VERSIONS
from .redline import redlines
from .search import ENCODER, retrieve

SECURE = os.getenv("SECURE_COOKIE") == "1"
if HOSTED and (DEMO or not SECURE or not PG or not storage.BUCKET or not os.getenv("JWT_SECRET")):
    raise RuntimeError(
        "Hosted workspaces require secure cookies, signing key, PostgreSQL and a bucket."
    )
TEMPORARY = DEMO and not PG and not storage.BUCKET
SECRET = secrets.token_urlsafe(48) if TEMPORARY else os.getenv("JWT_SECRET")
if not SECRET:
    if SECURE:
        raise RuntimeError("Set JWT_SECRET for HTTPS deployments.")
    key = DATA / "signing.key"
    if not key.exists():
        try:
            with key.open("x") as f:
                f.write(secrets.token_urlsafe(48))
        except FileExistsError:
            pass
    SECRET = key.read_text().strip()
if len(SECRET) < 32:
    raise RuntimeError("Use a random JWT_SECRET of at least 32 characters.")


@asynccontextmanager
async def lifespan(app):
    setup()
    yield


app = FastAPI(title="ContractIQ", version="1.0.0", lifespan=lifespan)
DB = Annotated[Session, Depends(session)]
buckets = defaultdict(deque)


@app.middleware("http")
async def protection(request, call_next):
    path = request.url.path
    if path.startswith("/api/") and request.method not in ("GET", "HEAD"):
        if request.headers.get("X-ContractIQ") != "1":
            return Response("Missing request header", 403)
        length = request.headers.get("content-length", "0")
        if not length.isdecimal() or len(length) > 12:
            return Response("Invalid body length", 400)
        if int(length) > (MAX_MB + 1) * 1024**2:
            return Response("PDF too large", 413)
        now_s = time.monotonic()
        group = (
            "auth"
            if path.startswith("/api/auth")
            else "upload"
            if path == "/api/contracts"
            else "api"
        )
        if len(buckets) > 4000:
            for k in list(buckets):
                if not buckets[k] or buckets[k][-1] < now_s - 60:
                    del buckets[k]
        queue = buckets[(request.client.host if request.client else "local", group)]
        while queue and queue[0] < now_s - 60:
            queue.popleft()
        if len(queue) >= {"auth": 20, "upload": 25, "api": 80}[group]:
            return Response("Too many requests", 429)
        queue.append(now_s)
    r = await call_next(request)
    if path.startswith("/api/"):
        r.headers["Cache-Control"] = "private, no-store"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    if path == "/" or path.startswith("/assets/"):
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'"
        )
    return r


# Each scrypt operation needs 32 MiB. Bound concurrent memory on the free service.
password_lock = Lock()


def password(value, salt):
    with password_lock:
        return _derive_password(value, salt)


def _derive_password(value, salt):
    return hashlib.scrypt(
        value.encode(),
        salt=bytes.fromhex(salt),
        n=2**15,
        r=8,
        p=1,
        maxmem=64 * 1024 * 1024,
    ).hex()


def current(req: Request, db: DB):
    try:
        payload = jwt.decode(
            req.cookies.get("ciq", ""),
            SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "nonce"]},
        )
        u = db.get(User, payload["sub"])
        if u and u.nonce == payload["nonce"]:
            if HOSTED and not u.email and u.created < now() - timedelta(days=7):
                return None
            return u
    except jwt.InvalidTokenError:
        pass
    return None


def user(req: Request, db: DB):
    u = current(req, db)
    if not u:
        raise HTTPException(401, "Please sign in again.")
    return u


Auth = Annotated[User, Depends(user)]


def issue(resp, u):
    token = jwt.encode(
        dict(sub=u.id, nonce=u.nonce, exp=int(time.time()) + 604800),
        SECRET,
        algorithm="HS256",
    )
    resp.set_cookie("ciq", token, httponly=True, samesite="strict", secure=SECURE, max_age=604800)
    return profile(u)


def profile(u):
    return dict(
        name=u.name,
        email=u.email,
        ai=bool(os.getenv("OPENAI_API_KEY")) and not (DEMO or HOSTED),
        demo=DEMO,
        hosted=HOSTED,
        temporary=TEMPORARY,
        limits=dict(mb=MAX_MB, pages=MAX_PAGES, scans=MAX_SCANS, versions=MAX_VERSIONS),
        encoder=ENCODER,
    )


@app.get("/api/health")
def health():
    return dict(
        status="ok",
        database="postgres" if PG else "sqlite",
        encoder=ENCODER,
        storage="object" if storage.BUCKET else "local",
        accounts=not TEMPORARY,
        queue="celery" if jobs.BROKER else "local",
    )


@app.post("/api/auth/session")
def bootstrap(req: Request, resp: Response, db: DB):
    u = current(req, db)
    if not u:
        jobs.examples()  # Load the model before acquiring a database write lock.
        if HOSTED:
            # Guest sessions cannot upload. Spare any legacy workspace with files.
            expired = (
                select(User.id)
                .where(
                    User.email.is_(None),
                    User.created < now() - timedelta(days=7),
                    ~select(Contract.id)
                    .where(Contract.owner == User.id, Contract.sample.is_(None))
                    .exists(),
                )
                .limit(20)
            )
            db.execute(
                delete(User)
                .where(User.id.in_(expired), User.email.is_(None))
                .execution_options(synchronize_session=False)
            )
        u = User()
        db.add(u)
        db.flush()
        jobs.seed(db, u.id)
        db.commit()
    return issue(resp, u)


class Credentials(BaseModel):
    email: str = Field(max_length=250, pattern=r"^\S+@\S+\.\S+$")
    password: str = Field(min_length=10, max_length=128)
    name: str = Field(default="", max_length=60)


@app.post("/api/auth/register")
def register(body: Credentials, resp: Response, u: Auth, db: DB):
    if TEMPORARY:
        raise HTTPException(403, "The temporary demo uses guest sessions only.")
    if u.email:
        raise HTTPException(409, "Already signed in.")
    salt = secrets.token_hex(16)
    u.password = salt + ":" + password(body.password, salt)
    u.name = body.name.strip() or body.email.split("@")[0]
    u.email = body.email.lower()
    u.nonce = uid()
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "That email is already registered.") from None
    return issue(resp, u)


@app.post("/api/auth/login")
def login(body: Credentials, resp: Response, db: DB):
    if TEMPORARY:
        raise HTTPException(403, "The temporary demo uses guest sessions only.")
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    salt, digest = u.password.split(":") if u else ("0" * 32, "")
    if not hmac.compare_digest(password(body.password, salt), digest):
        raise HTTPException(401, "Check your email and password.")
    return issue(resp, u)


@app.post("/api/auth/logout")
def logout(resp: Response, u: Auth, db: DB):
    u.nonce = uid()
    db.commit()
    resp.delete_cookie("ciq")
    return {"ok": True}


def owned(db, u, key, ready=False):
    d = db.scalar(select(Contract).where(Contract.owner == u.id, Contract.id == key))
    if not d:
        raise HTTPException(404, "Contract not found.")
    if ready and d.state != "ready":
        raise HTTPException(409, "This file is still being indexed or needs attention.")
    return d


def info(d):
    out = {
        k: getattr(d, k)
        for k in (
            "id",
            "family",
            "title",
            "version",
            "party",
            "expiry",
            "pages",
            "size",
            "state",
            "error",
            "sample",
        )
    }
    out["created"] = d.created.isoformat() + "Z"
    out["retry"] = d.state == "failed" or (
        d.state != "ready" and d.updated < now() - timedelta(minutes=10)
    )
    return out


@app.get("/api/contracts")
def contracts(u: Auth, db: DB):
    rows = db.scalars(
        select(Contract).where(Contract.owner == u.id).order_by(Contract.created.desc())
    ).all()
    return [info(d) for d in sorted(rows, key=lambda d: d.sample or 0)]


def expiry_value(v):
    if not v:
        return ""
    try:
        return date.fromisoformat(v).isoformat()
    except ValueError:
        raise HTTPException(422, "Enter an ISO date.") from None


@app.post("/api/contracts", status_code=202)
def upload(
    file: UploadFile,
    u: Auth,
    db: DB,
    party: str = Form("", max_length=100),
    expiry: str = Form(""),
    previous: str = Form(""),
):
    if HOSTED and not u.email:
        raise HTTPException(403, "Sign in to save a PDF to your workspace.")
    if PG:
        db.execute(select(User.id).where(User.id == u.id).with_for_update())
    old = owned(db, u, previous, True) if previous else None
    raw = file.file.read(MAX_MB * 1024**2 + 1)
    if len(raw) > MAX_MB * 1024**2:
        raise HTTPException(413, f"Choose a file up to {MAX_MB} MB.")
    if not raw.startswith(b"%PDF-"):
        raise HTTPException(415, "Only PDF documents are supported.")
    checksum = hashlib.sha256(raw).hexdigest()
    if db.scalar(select(Contract).where(Contract.owner == u.id, Contract.checksum == checksum)):
        raise HTTPException(409, "This PDF is already in your workspace.")
    if db.scalar(select(func.count()).select_from(Contract).filter_by(owner=u.id)) >= MAX_VERSIONS:
        raise HTTPException(
            409,
            f"This workspace holds up to {MAX_VERSIONS} PDF versions. Delete a version to add another.",
        )
    key = uid()
    name = (file.filename or "Contract.pdf").replace("\\", "/").split("/")[-1][:150]
    d = Contract(
        id=key,
        owner=u.id,
        party=party.strip() or (old.party if old else ""),
        expiry=expiry_value(expiry) or (old.expiry if old else ""),
        title=old.title
        if old
        else (name.removesuffix(".pdf").removesuffix(".PDF").strip() or "Contract"),
        filename=name,
        size=len(raw),
        checksum=checksum,
    )
    if old:
        d.family = old.family
        d.version = 1 + db.scalar(
            select(func.max(Contract.version)).filter_by(family=old.family, owner=u.id)
        )
    try:
        storage.put(key, raw)
    except Exception:
        raise HTTPException(503, "File storage is unavailable. Try again later.") from None
    db.add(d)
    try:
        db.commit()
    except Exception:
        storage.remove(key)
        raise
    jobs.schedule(key)
    return info(d)


@app.get("/api/contracts/{key}")
def one(key: str, db: DB, u: Auth):
    return info(owned(db, u, key))


@app.post("/api/contracts/{key}/retry")
def retry(key: str, db: DB, u: Auth):
    d = owned(db, u, key)
    if not info(d)["retry"]:
        raise HTTPException(409, "This version cannot be retried yet.")
    d.state = "queued"
    d.error = ""
    db.commit()
    jobs.schedule(key)
    return info(d)


@app.get("/api/contracts/{key}/file")
def file_response(key: str, db: DB, u: Auth):
    d = owned(db, u, key, True)
    try:
        content = storage.read(d)
    except Exception:
        raise HTTPException(503, "Unable to load the stored PDF. Retry shortly.") from None
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "inline; filename*=UTF-8''" + quote(d.title + ".pdf", safe="")
        },
    )


class Details(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    party: str = Field(default="", max_length=100)
    expiry: str = ""


@app.patch("/api/contracts/{key}")
def details(key: str, values: Details, db: DB, u: Auth):
    d = owned(db, u, key)
    if not values.title.strip():
        raise HTTPException(422, "Give the contract a title.")
    d.title = values.title.strip()
    d.party = values.party.strip()
    d.expiry = expiry_value(values.expiry)
    db.commit()
    return info(d)


@app.delete("/api/contracts/{key}")
def discard(key: str, db: DB, u: Auth):
    d = owned(db, u, key)
    refs = select(ReviewSource.review).where(ReviewSource.doc == key)
    db.execute(delete(Review).where(Review.owner == u.id, Review.id.in_(refs)))
    if not d.sample:
        try:
            storage.remove(key)
        except Exception:
            raise HTTPException(503, "Could not delete the file. Retry shortly.") from None
    db.delete(d)
    db.commit()
    return {"ok": True}


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=900)
    ids: list[str] = Field(min_length=1, max_length=12)
    ai: bool = False
    summary: bool = False
    parent: str | None = Field(default=None, max_length=80)


@app.post("/api/ask")
def ask(body: Question, db: DB, u: Auth):
    start = time.perf_counter()
    docs = [owned(db, u, k, True) for k in dict.fromkeys(body.ids)]
    q = body.question.strip()
    if not q:
        raise HTTPException(422, "Enter a question.")
    if body.summary and len(docs) != 1:
        raise HTTPException(422, "Select one PDF for an overview.")
    if body.ai and (DEMO or HOSTED or not os.getenv("OPENAI_API_KEY")):
        raise HTTPException(409, "AI synthesis is disabled.")
    previous = None
    if body.parent:
        previous = db.scalar(select(Review).filter_by(owner=u.id, id=body.parent))
        if not previous or len(docs) != 1 or previous.payload["ids"] != [docs[0].id]:
            raise HTTPException(404, "Previous answer unavailable. Start a new chat.")
    query = contextualize(q, previous) if not body.summary else q
    data = respond(db, u.id, docs, query, body.ai, body.summary)
    if len(docs) == 1 and not body.summary:
        answer_excerpt(data, q)
        if previous:
            data["parent"] = previous.id
        if query != q:
            data["search_query"] = query
    data["ids"] = [d.id for d in docs]
    r = Review(
        owner=u.id,
        question=q,
        payload=data,
        duration_ms=round(1000 * (time.perf_counter() - start), 1),
    )
    db.add(r)
    db.flush()
    db.add_all([ReviewSource(doc=d.id, review=r.id) for d in docs])
    if HOSTED:
        earlier = (
            select(Review.id).where(Review.owner == u.id).order_by(Review.created.desc()).offset(60)
        )
        db.execute(
            delete(Review)
            .where(Review.id.in_(earlier))
            .execution_options(synchronize_session=False)
        )
    db.commit()
    return review_info(r)


def review_info(r):
    return dict(
        id=r.id,
        question=r.question,
        created=r.created.isoformat() + "Z",
        ms=r.duration_ms,
        **r.payload,
    )


@app.get("/api/history")
def history(db: DB, u: Auth):
    return [
        review_info(r)
        for r in db.scalars(
            select(Review).filter_by(owner=u.id).order_by(Review.created.desc()).limit(60)
        )
    ]


@app.delete("/api/history")
def clear(db: DB, u: Auth):
    db.execute(delete(Review).filter_by(owner=u.id))
    db.commit()
    return {"ok": True}


class Pair(BaseModel):
    ids: list[str] = Field(min_length=2, max_length=2)


@app.post("/api/redline")
def redline(body: Pair, db: DB, u: Auth):
    if body.ids[0] == body.ids[1]:
        raise HTTPException(422, "Choose two different files.")
    return redlines(db, [owned(db, u, k, True) for k in body.ids])


@app.post("/api/compare")
def compare(body: Pair, db: DB, u: Auth):
    from .answer import ref

    if body.ids[0] == body.ids[1]:
        raise HTTPException(422, "Choose two different files.")
    docs = [owned(db, u, k, True) for k in body.ids]
    topics = [
        "Payment terms",
        "Termination for convenience",
        "Termination for breach",
        "Renewal",
        "Effective date and expiry",
        "Confidentiality",
        "Liability cap",
        "Governing law",
        "Data protection",
    ]
    rows = []
    for topic in topics:
        pair = {
            d.id: ref(d, ranked[0][1])
            for d, ranked in retrieve(db, u.id, docs, topic)
            if ranked and ranked[0][2]
        }
        items = [pair.get(d.id) for d in docs]
        rows.append(
            dict(
                topic=topic,
                sources=items,
                same=all(items) and items[0]["quote"] == items[1]["quote"],
            )
        )
    return rows


static = ROOT / "frontend/dist"
if static.is_dir():
    app.mount("/", StaticFiles(directory=static, html=True), name="spa")
