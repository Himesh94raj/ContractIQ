"""Independent smoke check with a different layout and new questions. Run locally."""

import json
from hashlib import sha256
from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from backend.answer import respond
from backend.db import Chunk, Contract, Session, User, setup
from backend.extract import extract
from backend.search import ENCODER, indexed

# One deliberately different amendment. Do not use this file to tune search rules.
amendment = [
    (
        "8.1",
        "Remuneration",
        "The designer receives EUR 1,800 for each accepted illustration. Invoices fall due 21 calendar days after acceptance.",
    ),
    (
        "8.2",
        "Ending the engagement",
        "Only the client may cancel for convenience, on six weeks of written notice. Neither party may terminate during the first 90 days.",
    ),
    (
        "8.3",
        "Extension",
        "A further twelve months requires a countersigned order. There is no automatic renewal.",
    ),
    (
        "8.4",
        "Confidential material",
        "Pricing schedules must remain secret for seven years after the last delivery.",
    ),
    (
        "8.5",
        "Dispute resolution",
        "A dispute goes to binding arbitration in Dublin. The arbitrator is appointed jointly.",
    ),
    (
        "8.6",
        "Intellectual property",
        "The artist keeps the original sketches. Rights to the final illustrations pass upon full payment.",
    ),
    (
        "8.7",
        "Insurance",
        "The studio must carry professional indemnity insurance of EUR 500,000 for the duration of the work.",
    ),
    (
        "8.8",
        "Records",
        "The supplier shall destroy source files 90 days after the customer signs off on the final artwork.",
    ),
]
cases = [
    ("How soon are invoices due?", "8.1"),
    ("Which side can cancel the engagement?", "8.2"),
    ("Is an extension automatic?", "8.3"),
    ("For how long must pricing stay secret?", "8.4"),
    ("In what city will arbitration happen?", "8.5"),
    ("Who gets the sketches?", "8.6"),
    ("What insurance cover is required?", "8.7"),
    ("When are files destroyed?", "8.8"),
    ("Is a refund issued for rejected work?", ""),
    ("May the artist work with competitors?", ""),
    ("What tax rate applies to invoices?", ""),
    ("Which currency applies to the travel allowance?", ""),
]


def run():
    data = BytesIO()
    pdf = Canvas(data)
    for i, (label, title, body) in enumerate(amendment):
        y = 758 - 85 * i
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, label + " " + title)
        pdf.setFont("Helvetica", 10)
        from reportlab.lib.utils import simpleSplit

        for j, line in enumerate(simpleSplit(body, "Helvetica", 10, 500)):
            pdf.drawString(48, y - 18 - 15 * j, line)
    pdf.save()
    n, chunks = extract(data.getvalue())
    setup()
    with Session() as db:
        user = User()
        db.add(user)
        db.flush()
        doc = Contract(
            owner=user.id,
            title="Independent illustration amendment",
            state="ready",
            pages=n,
            encoder=ENCODER,
            checksum=sha256(data.getvalue()).hexdigest(),
        )
        db.add(doc)
        db.flush()
        db.add_all(Chunk(doc=doc.id, **r) for r in indexed(chunks))
        db.flush()
        checks = []
        for q, expected in cases:
            result = respond(db, user.id, [doc], q, False)
            got = [s["clause"] for s in result["sources"]]
            checks.append(
                dict(
                    question=q,
                    expected=expected or None,
                    returned=got,
                    passed=expected in got if expected else not got,
                )
            )
        db.rollback()
    return {
        "encoder": ENCODER,
        "passed": sum(r["passed"] for r in checks),
        "n": len(checks),
        "cases": checks,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
