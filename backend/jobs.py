"""Durable job state with atomic claims. Stale or failed jobs can be retried."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from sqlalchemy import delete, update

from .db import ROOT, Chunk, Contract, Session
from .extract import extract
from .search import ENCODER, indexed
from .storage import read

executor = ThreadPoolExecutor(max_workers=1)
BROKER = os.getenv("REDIS_URL")


def process(key):
    with Session() as db:
        claimed = db.execute(
            update(Contract)
            .where(Contract.id == key, Contract.state == "queued")
            .values(state="processing")
        )
        db.commit()
        if not claimed.rowcount:
            return
        doc = db.get(Contract, key)
        if not doc:
            return
        try:
            raw = read(doc)
            if hashlib.sha256(raw).hexdigest() != doc.checksum:
                raise ValueError("The stored file has changed. Please upload it again.")
            n, chunks = extract(raw)
            rows = indexed(chunks)
            db.execute(delete(Chunk).where(Chunk.doc == key))
            db.add_all([Chunk(doc=key, **r) for r in rows])
            doc.pages = n
            doc.encoder = ENCODER
            doc.state = "ready"
            doc.error = ""
            db.commit()
        except Exception as exc:
            db.rollback()
            message = (
                str(exc)
                if isinstance(exc, ValueError) and len(str(exc)) < 130
                else "Processing failed. Check the PDF and model configuration, then retry."
            )
            db.execute(
                update(Contract).where(Contract.id == key).values(state="failed", error=message)
            )
            db.commit()


if BROKER:
    from celery import Celery

    celery = Celery("contractiq", broker=BROKER)
    celery.conf.update(
        task_ignore_result=True,
        task_serializer="json",
        accept_content=["json"],
        broker_connection_timeout=4,
    )
    worker = celery.task(name="index_contract")(process)


def schedule(key):
    if not BROKER:
        executor.submit(process, key)
        return
    try:
        worker.apply_async(args=[key], retry=False)
    except Exception:
        with Session() as db:
            db.execute(
                update(Contract)
                .where(Contract.id == key)
                .values(state="failed", error="Queue unavailable. Retry shortly.")
            )
            db.commit()


@lru_cache(maxsize=1)
def examples():
    cache = ROOT / "samples" / "minilm-index.json"
    if ENCODER == "minilm" and cache.exists():
        return json.loads(cache.read_text())
    output = []
    for i, item in enumerate(json.loads((ROOT / "samples/index.json").read_text()), 1):
        raw = (ROOT / "samples" / item["file"]).read_bytes()
        n, rows = extract(raw)
        output.append(
            (
                dict(
                    sample=i,
                    title=item["title"],
                    party=item["party"],
                    expiry=item["expiry"],
                    filename=item["file"],
                    version=1,
                    pages=n,
                    size=len(raw),
                    encoder=ENCODER,
                    state="ready",
                    checksum=hashlib.sha256(raw).hexdigest(),
                ),
                indexed(rows),
            )
        )
    return output


def seed(db, owner):
    examples_with_docs = [(Contract(owner=owner, **meta), rows) for meta, rows in examples()]
    db.add_all([doc for doc, _ in examples_with_docs])
    db.flush()
    db.add_all([Chunk(doc=doc.id, **row) for doc, rows in examples_with_docs for row in rows])
