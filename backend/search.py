"""Document-scoped vector and keyword retrieval with reciprocal rank fusion."""

import hashlib
import math
import os
import re
from collections import Counter
from functools import lru_cache
from threading import Lock

import numpy as np
from sqlalchemy import func, select, text

from .db import PG, Chunk, Contract
from .limits import SMALL

INFERENCE = Lock()
MINI = "sentence-transformers/all-MiniLM-L6-v2"
ENCODER = os.getenv("EMBEDDER", "minilm")
if ENCODER not in ("minilm", "offline"):
    raise ValueError("Unknown EMBEDDER")


@lru_cache
def model():
    from fastembed import TextEmbedding

    return TextEmbedding(MINI, threads=2)


STOP = set(
    [
        "who",
        "which",
        "what",
        "are",
        "where",
        "when",
        "many",
        "much",
        "will",
        "may",
        "should",
        "how",
        "under",
        "any",
        "there",
        "must",
        "take",
        "were",
        "does",
        "did",
        "was",
        "about",
        "from",
        "that",
        "have",
        "has",
        "this",
        "their",
        "those",
        "into",
        "over",
        "only",
        "with",
        "than",
        "your",
        "they",
        "each",
        "give",
        "need",
        "them",
        "for",
        "and",
        "the",
        "both",
        "without",
        "please",
        "contract",
        "contracts",
        "agreement",
        "agreements",
        "section",
        "clause",
        "find",
        "show",
        "all",
        "tell",
        "days",
        "day",
        "month",
        "months",
        "year",
        "years",
        "period",
        "terms",
        "term",
        "written",
        "before",
        "after",
        "summary",
        "summarize",
        "summary",
    ]
)
STOP.update(
    "is do to of it be or in on by as if we at us an am can me my you per its for out and provide get long please say concerning regarding".split()
)
# A related clause alone cannot establish these specific obligations.
REQUIRED = [
    (
        r"penalt(?:y|ies)|late (?:fees?|charges?)|overdue",
        r"penalt(?:y|ies)|late (?:fees?|payments?|charges?)|overdue|default interest|interest (?:shall|will|of|at|on)",
    ),
    (r"insur(?:e|ance|ed)", r"insur(?:e|ance|ed)|policy coverage"),
    (r"arbitrat", r"arbitrat"),
    (r"indemn", r"indemn|hold harmless"),
    (r"non[- ]?compet", r"non[- ]?compet|competing business"),
    (r"force majeure", r"force majeure|acts? of god"),
    (r"severance", r"severance"),
    (r"refund", r"refund|reimburs"),
]
GROUPS = [
    "terminate termination cancel cancellation end ending exit terminated terminating",
    "pay paid payment payments payable invoice invoices invoicing billing fees fee cost price compensation",
    "expiry expires expiration expire lapses ends",
    "renew renewed renews renewal renewals extend extension automatic automatically",
    "law jurisdiction govern governing governs",
    "confidentiality confidential secret secrecy nondisclosure disclose disclosure private",
    "notice notify notification",
    "damage damages liability liabilities cap limit limited",
    "parties party signatories",
    "work scope services deliverables service",
    "start starts effective effect commence commencement",
    "rights ownership intellectual copyright ip",
    "breach breaches violation default",
    "cure remedy remedies",
    "security data privacy protection",
    "convenience cause",
]
SYN = {s: g.split()[0] for g in GROUPS for s in g.split()}


def tokens(s):
    return [
        SYN.get(w, w) for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 1 and w not in STOP
    ]


def embed(texts, encoder=ENCODER):
    if encoder == "minilm":
        # lru_cache alone can load the model twice on simultaneous cold requests.
        with INFERENCE:
            return [v.tolist() for v in model().embed(texts, batch_size=2 if SMALL else 16)]
    vectors = []
    for t in texts:
        v = np.zeros(384)
        for w in tokens(t):
            v[int.from_bytes(hashlib.blake2b(w.encode(), digest_size=4).digest(), "big") % 384] += 1
        vectors.append((v / (np.linalg.norm(v) or 1)).tolist())
    return vectors


def indexed(chunks):
    vecs = embed([(r["heading"] + " " + r["body"]).strip() for r in chunks])
    return [{**r, "embedding": v} for r, v in zip(chunks, vecs, strict=True)]


def candidates(db, owner, doc, q, vec, limit=18):
    # Always restrict the document and its owner in the database query.
    base = (
        select(Chunk)
        .join(Contract, Chunk.doc == Contract.id)
        .where(Contract.owner == owner, Contract.state == "ready", Contract.id == doc.id)
    )
    if PG:
        vector = db.scalars(base.order_by(Chunk.embedding.cosine_distance(vec)).limit(limit)).all()
        query = func.plainto_tsquery("english", q)
        idx = func.to_tsvector(text("'english'"), Chunk.heading + " " + Chunk.body)
        words = db.scalars(
            base.where(idx.op("@@")(query)).order_by(func.ts_rank(idx, query).desc()).limit(limit)
        ).all()
        keys = set(tokens(q))
        extra = base.where(Chunk.heading != "").limit(120)
        matched = [r for r in db.scalars(extra) if keys.intersection(tokens(r.heading))]
        numbers = re.findall(r"\b\d+(?:\.\d+)+\b", q)
        exact = db.scalars(base.where(Chunk.clause.in_(numbers))).all() if numbers else []
        return list({r.id: r for r in vector + words + matched + exact}.values())
    return db.scalars(base.order_by(Chunk.position)).all()


def rank(rows, q, vec, mode="rerank", encoder=ENCODER):
    if not rows:
        return []
    keys = set(tokens(q))
    label = re.findall(r"(?:clause|section|article|§)\s*(\d+(?:\.\d+)*)", q, re.IGNORECASE)
    freq = [Counter(tokens(r.heading + " " + r.body)) for r in rows]
    weights = {k: math.log(1 + (len(rows) + 1) / (sum(k in f for f in freq) + 1)) for k in keys}
    scores = []
    for r, f in zip(rows, freq):
        match = set(f) & keys
        title = set(tokens(r.heading))
        exact = int(r.clause in label)
        lexical = sum(weights[w] * f[w] / (f[w] + 0.6 + 0.008 * sum(f.values())) for w in match)
        lexical += 1.5 * len(title & keys) + 10 * exact
        sim = float(np.dot(r.embedding, vec))
        coverage = len(match) / max(1, len(keys))
        scores.append((lexical, sim, coverage, exact, len(title & keys)))

    def ranks(col):
        return {i: j for j, i in enumerate(sorted(range(len(rows)), key=lambda i: -scores[i][col]))}

    lexical_rank, dense_rank = ranks(0), ranks(1)
    result = []
    for i, (lex, sim, cov, exact, head) in enumerate(scores):
        fusion = 1 / (15 + dense_rank[i]) + (1 / (15 + lexical_rank[i]) if lex > 0 else 0)
        score = sim if mode == "vector" else fusion
        if mode == "rerank":
            score = 5 * fusion + 0.6 * sim + 0.65 * cov + 0.23 * head + 2 * exact
            if (
                "terminate" in keys
                and "breach" not in keys
                and "convenience" in tokens(rows[i].heading)
            ):
                score += 0.26
        reliable = (
            bool(exact)
            if label
            else (
                cov >= 0.48
                or (cov > 0 and sim > 0.40 and encoder == "minilm")
                or (encoder == "minilm" and sim > 0.58)
            )
        )
        if reliable:
            passage = rows[i].heading + " " + rows[i].body
            reliable = all(
                not re.search(trigger, q, re.I) or re.search(proof, passage, re.I)
                for trigger, proof in REQUIRED
            )
        result.append((score, rows[i], reliable))
    return sorted(result, key=lambda a: -a[0])


def retrieve(db, owner, docs, q, mode="rerank"):
    vectors = {name: embed([q], name)[0] for name in {d.encoder for d in docs}}
    results = []
    for d in docs:
        v = vectors[d.encoder]
        rows = candidates(db, owner, d, q, v)
        results.append((d, rank(rows, q, v, mode, d.encoder)))
    return sorted(results, key=lambda item: -(item[1][0][0] if item[1] else 0))
