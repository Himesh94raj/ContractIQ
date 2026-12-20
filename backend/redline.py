"""Align passages one-to-one before comparing the words in each pair."""

import re
from collections import defaultdict
from difflib import SequenceMatcher

import numpy as np
from sqlalchemy import select

from .answer import normalized, ref
from .db import Chunk


def changes(a, b):
    # Preserve punctuation, whitespace and the original spelling for either side.
    pattern = r"\s+|\w+|[^\w\s]"
    left, right = [re.findall(pattern, x) for x in (a, b)]
    pieces = []
    for op, i, j, k, end in SequenceMatcher(None, left, right).get_opcodes():
        if op == "equal":
            pieces.append(["same", "".join(left[i:j])])
        else:
            if i < j:
                pieces.append(["delete", "".join(left[i:j])])
            if k < end:
                pieces.append(["insert", "".join(right[k:end])])
    return pieces


def align(a, b, semantic):
    used = set()
    pairs = {}
    for key in (lambda r: normalized(r.body), lambda r: normalized(r.heading or "")):
        index = defaultdict(list)
        for j, row in enumerate(b):
            if j not in used and key(row):
                index[key(row)].append(j)
        for i, row in enumerate(a):
            if i in pairs or not index.get(key(row)):
                continue
            options = index[key(row)]
            j = min(options, key=lambda n: (b[n].clause != row.clause, abs(n - i)))
            options.remove(j)
            used.add(j)
            pairs[i] = j
    # Require reciprocal best matches for renamed or unnumbered clauses.
    left = [i for i in range(len(a)) if i not in pairs]
    right = [j for j in range(len(b)) if j not in used]
    if left and right:

        def vectors(rows, indices):
            v = np.asarray([rows[i].embedding for i in indices], dtype=np.float32)
            return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)

        sim = vectors(a, left) @ vectors(b, right).T
        back = sim.argmax(axis=0)
        for k, end in enumerate(sim.argmax(axis=1)):
            if back[end] == k and sim[k, end] >= (0.77 if semantic else 0.58):
                pairs[left[k]] = right[end]
                used.add(right[end])
    return [(r, b[pairs[i]] if i in pairs else None) for i, r in enumerate(a)] + [
        (None, r) for j, r in enumerate(b) if j not in used
    ]


def redlines(db, docs):
    a, b = [
        db.scalars(select(Chunk).filter_by(doc=d.id).order_by(Chunk.position)).all() for d in docs
    ]
    result = []

    def content(r):
        return " ".join(filter(None, [r.clause, r.heading, r.body])) if r else ""

    for x, y in align(a, b, all(d.encoder == "minilm" for d in docs)):
        old, new = content(x), content(y)
        if old == new:
            continue
        result.append(
            dict(
                kind="Added" if not x else "Removed" if not y else "Edited",
                parts=changes(old, new),
                sources=[ref(d, r) if r else None for d, r in zip(docs, [x, y], strict=True)],
            )
        )
    return result
