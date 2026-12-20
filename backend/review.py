"""Local contract review. Every reported value retains its original PDF passage."""

import re
from functools import lru_cache

import numpy as np

from .search import embed

MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
DATE = rf"(?:\d{{4}}-\d\d-\d\d|\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{2,4}}|\d{{1,2}} {MONTH} \d{{4}}|{MONTH} \d{{1,2}},? \d{{4}})"
MONEY = r"(?:USD|INR|GBP|EUR|[$₹£€])\s*[\d,]+(?:\.\d+)?"
DAYS = r"\d+\s+(?:(?:calendar|business|working) )?days?"
FIELDS = [
    ("Parties", r"\bbetween\s+(.{1,110}? and .{1,110}?)(?=\.(?:\s|$)|[,;]|$)"),
    (
        "Effective date",
        rf"\b(?:effective(?: date)?|takes effect|commences)(?: as of| on| is)?[ :]+({DATE})",
    ),
    ("Expiry", rf"\b(?:expir(?:es|y|ation)(?: date)?|ends)(?: on| is)?[ :]+({DATE})"),
    (
        "Term",
        r"\b(?:initial term|term of)(?: is| of)?[ :]+((?:\d+|one|two|three) (?:years?|months?))",
    ),
    ("Fee", rf"\b(?:fee|price|rent|payment)(?: is| of)?[ :]+({MONEY})"),
    (
        "Payment deadline",
        rf"\b(?:invoice|payable|payment|pay)\w*\b[^.;]{{0,90}}?\b((?:within|in) {DAYS}|net \d+)",
    ),
    ("Net terms", r"^\s*(net \d+)\b"),
    (
        "Liability limit",
        rf"\bliability\b[^.;]{{0,80}}?(?:limited to|capped at|not exceed) ({MONEY})",
    ),
    ("Notice", rf"\b({DAYS})['’]? (?:of )?(?:prior )?(?:written )?notice\b"),
    (
        "Non-renewal notice",
        rf"\b(?:non[- ]renewal|notice of cancellation)\b[^.;]{{0,55}}?({DAYS} before [\w -]+)",
    ),
    (
        "Obligation",
        r"(?:^|[.;] )([^.;]{1,75}?\b(?:shall|must|is required to)\b[^;]{1,155}?(?:\.(?= |$)|$))",
    ),
]

# The final phrase in each row is a semantic search query, never an asserted fact.
RISKS = [
    (
        "Uncapped liability",
        r"unlimited liability|uncapped liability|liability (?:is |shall be )?(?:unlimited|uncapped)|liability (?:shall |will )?not be capped|no (?:limit|cap) on liability",
        "Check which claims fall outside a financial cap.",
        "Liability for damages has no upper limit.",
    ),
    (
        "Automatic renewal",
        r"automatic(?:ally)? renewal|automatically renews?|renews? automatically|automatically (?:extend|roll over)s?",
        "Check the opt-out deadline and how to send notice.",
        "The contract renews automatically unless cancelled before expiry.",
    ),
    (
        "Late fees or penalties",
        r"penalt(?:y|ies)|late (?:fee|charge)s?|liquidated damages",
        "Check the trigger, grace period and maximum charge.",
        "Late payments incur additional fees or penalties.",
    ),
    (
        "Non-compete",
        r"non[- ]compete|covenant not to compete|shall not compete",
        "Check the restricted activities, territory and duration.",
        "The contractor cannot compete with the client.",
    ),
    (
        "Indemnity",
        r"indemnif(?:y|ies|ication)|hold harmless",
        "Check who pays defence costs and which claims qualify.",
        "One party must indemnify the other against third-party claims.",
    ),
    (
        "Unilateral changes",
        r"(?:unilaterally |at its sole discretion,? )(?:amend|modify|change)|(?:amend|modify|change)[^.;]{0,55}(?:sole discretion|without (?:prior )?consent)",
        "Check whether the other party can reject changes or exit.",
        "One party can modify the terms without the other's consent.",
    ),
]
NEGATIVE = re.compile(
    r"\b(?:no|not|without|never|excludes?|waives?|prohibits?)(?: an? | any | be | apply to | require | permit | for | )$",
    re.I,
)


@lru_cache(maxsize=1)
def prototypes():
    return np.asarray(embed([rule[3] for rule in RISKS], "minilm"), dtype=np.float32)


def screen(rows, encoder):
    scores = None
    if encoder == "minilm" and rows:
        try:
            scores = np.asarray([r.embedding for r in rows], dtype=np.float32) @ prototypes().T
        except (RuntimeError, ValueError, OSError):
            pass
    hits = []
    for j, (name, pattern, check, _) in enumerate(RISKS):
        candidates = []
        for i, row in enumerate(rows):
            body = " ".join(row.body.split())
            matches = list(re.finditer(rf"\b(?:{pattern})\b", body, re.I))
            score = float(scores[i, j]) if scores is not None else 0
            direct = any(
                not NEGATIVE.search(body[: m.start()])
                and not re.match(
                    r" (?:is|are|shall be|will be) (?:not |waived|excluded|prohibited)",
                    body[m.end() :],
                    re.I,
                )
                for m in matches
            )
            if direct:
                candidates.append((True, score, i))
            elif (
                not matches
                and score >= 0.68
                and not (
                    name == "Uncapped liability"
                    and re.search(
                        r"\b(?:limited to|capped at|cap of|maximum liability)\b", body, re.I
                    )
                )
                and not re.search(r"\b(?:no|not|never|without|excludes?|waived)\b", body, re.I)
            ):
                candidates.append((False, score, i))
        for direct, _, i in sorted(candidates, key=lambda x: (x[0], x[1]), reverse=True)[:2]:
            prefix = "Review" if direct else "Possible related passage"
            hits.append((rows[i], f"{prefix} · {name}. {check}"))
    note = (
        "MiniLM ranked passages by similarity to six risk topics. "
        if scores is not None
        else "Using wording checks only. "
    )
    if not hits:
        note += "No matching risk indicators found. "
    return (
        hits,
        note
        + "Showing up to two passages per topic. Check exceptions and omissions manually. A clear screen does not establish safety.",
    )


def extract_fields(rows):
    hits, seen = [], set()
    for name, pattern in FIELDS:
        for row in rows:
            match = re.search(pattern, " ".join(row.body.split()), re.I)
            if match and (name, match[1]) not in seen:
                hits.append((row, f"{name} · {match[1]}"))
                seen.add((name, match[1]))
                if sum(k == name for k, _ in seen) >= 2:
                    break
    return hits, (
        "Extracted up to two distinct values per field. " if hits else "No supported values found. "
    ) + "Check the quoted wording for conditions and missing terms."
