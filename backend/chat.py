"""Ground short follow-ups in an authorized prior answer."""

import re

from .review import FIELDS

FOLLOW = re.compile(
    r"\b(it|that|this|they|those|these|them|there|its|then|the same)\b|^(and |how (much|long)|when|who|what about|explain|tell me more|any exceptions|where)",
    re.I,
)
TOPIC = re.compile(
    r"\b(?:liability|payment|invoice|fees?|renew\w*|terminat\w*|confidential\w*|indemn\w*|governing law|breach|expiry|expire\w*|data protection|intellectual property|penalt\w*|section \d+)\b",
    re.I,
)


def contextualize(q, previous):
    if not previous or not FOLLOW.search(q) or TOPIC.search(q):
        return q
    first = next(iter(previous.payload["sources"]), None)
    if not first:
        return q
    topic = first["heading"] or previous.payload.get("search_query", previous.question)[:160]
    return f"{topic} — {q}"


def answer_excerpt(data, q):
    if data["mode"] != "Extracts" or not data["sources"]:
        return
    source = data["sources"][0]
    body = " ".join(source["quote"].split())
    # Use verbatim spans, with the full clause immediately below for qualification.
    for intent, fields in [
        (r"non.renew|opt.out|renewal notice", ["Non-renewal notice"]),
        (r"expir|when does it end", ["Expiry"]),
        (r"effective|start|commenc", ["Effective date"]),
        (r"how much|fee|amount|cap|limit", ["Liability limit", "Fee"]),
        (
            r"when|how long|days|notice|deadline|how soon",
            ["Payment deadline", "Notice", "Non-renewal notice"],
        ),
        (r"who|parties", ["Parties"]),
    ]:
        if re.search(intent, q, re.I):
            for name, pattern in FIELDS:
                if name in fields and (m := re.search(pattern, body, re.I)):
                    phrases = {
                        "Payment deadline": "The payment deadline is",
                        "Fee": "The listed fee is",
                        "Liability limit": "The stated limit is",
                        "Expiry": "The listed expiry date is",
                        "Effective date": "The effective date is",
                        "Notice": "The notice period is",
                        "Non-renewal notice": "The non-renewal notice deadline is",
                        "Parties": "The named parties are",
                    }
                    source["claim"] = f"{phrases[name]} {m[1]}."
                    return
