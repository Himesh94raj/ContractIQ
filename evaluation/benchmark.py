"""Run a reproducible retrieval benchmark on disposable, synthetic data."""

import json
import statistics
import time

import numpy as np
from sqlalchemy import select

from backend.answer import respond
from backend.db import PG, Contract, Session, User, setup
from backend.jobs import seed
from backend.search import ENCODER, retrieve

# One labelled evidence clause for each answerable question. Each template
# is repeated across all six demo PDFs. Empty labels represent missing facts.
cases = [
    ("Who are the contracting parties?", "1.1"),
    ("When does this agreement expire?", "1.2"),
    ("What services or activities are in scope?", "1.3"),
    ("What are the payment terms?", "1.4"),
    ("What is the invoice deadline?", "1.4"),
    ("How long do confidentiality obligations last?", "2.1"),
    ("How quickly must a data breach be reported?", "2.2"),
    ("Who owns existing intellectual property?", "2.3"),
    ("Is liability capped?", "2.4"),
    ("What is the notice period for termination without cause?", "3.1"),
    ("Can we cancel for convenience?", "3.1"),
    ("How long do we have to cure a material breach?", "3.2"),
    ("Does it automatically renew?", "3.3"),
    ("What law governs disputes?", "3.4"),
    ("What does section 2.4 say?", "2.4"),
    ("Is a cafeteria menu included?", ""),
    ("What is the maternity leave policy?", ""),
    ("What is the penalty for late payment?", ""),
    ("Is there insurance for flood damage?", ""),
    ("What does clause 9.6 say?", ""),
]


def run():
    setup()
    results = {}
    with Session() as db:
        user = User()
        db.add(user)
        db.flush()
        seed(db, user.id)
        db.flush()
        docs = db.scalars(select(Contract).where(Contract.owner == user.id)).all()
        for mode in ["vector", "hybrid", "rerank"]:
            durations = []
            hits = top = total = 0
            misses = []
            for question, expected in cases:
                if not expected:
                    continue
                for d in docs:
                    t = time.perf_counter()
                    ranked = retrieve(db, user.id, [d], question, mode)[0][1]
                    durations.append(1000 * (time.perf_counter() - t))
                    labels = [r.clause for _, r, _ in ranked[:5]]
                    top += int(expected == labels[0])
                    hits += int(expected in labels)
                    total += 1
                    if labels[0] != expected:
                        misses.append([d.sample, question, labels[0], expected])
            results[mode] = {
                "answerable": total,
                "top1": top,
                "top5": hits,
                "median_ms": round(statistics.median(durations), 2),
                "p95_ms": round(float(np.percentile(durations, 95)), 2),
                "top1_errors": misses,
            }
        rejected = answered = 0
        false_hits = []
        missing = []
        for question, expected in cases:
            for d in docs:
                src = respond(db, user.id, [d], question, False)["sources"]
                if not expected:
                    rejected += int(not src)
                    if src:
                        false_hits.append([d.sample, question, src[0]["clause"]])
                else:
                    ok = expected in [s["clause"] for s in src]
                    answered += int(ok)
                    if not ok:
                        missing.append([d.sample, question])
        results["extracts"] = {
            "expected_clause_returned": answered,
            "absent_rejected": rejected,
            "absent_count": len(docs) * sum(not e for q, e in cases),
            "false_hits": false_hits,
            "missing": missing,
        }
        db.rollback()
    return {
        "encoder": ENCODER,
        "database": "postgres" if PG else "sqlite",
        "templates": len(cases),
        "documents": len(docs),
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
