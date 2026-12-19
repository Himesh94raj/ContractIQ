"""Rebuild the six fictional PDF fixtures. No network, identity or company data."""

import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1] / "samples"
SPECS = [
    (
        "Master Services Agreement",
        "Northstar Labs",
        "2026-02-01",
        "2028-01-31",
        30,
        30,
        "$12,000",
        "a monthly product design and engineering service",
        "New York",
        3,
    ),
    (
        "Mutual Non-Disclosure Agreement",
        "Forma Studio",
        "2026-01-14",
        "2027-01-13",
        14,
        0,
        "",
        "the exchange of product research and financial forecasts",
        "California",
        5,
    ),
    (
        "Software License Agreement",
        "Orbit Systems",
        "2025-07-01",
        "2027-06-30",
        60,
        15,
        "$8,400",
        "a non-exclusive annual license for up to 80 named users",
        "Washington",
        2,
    ),
    (
        "Data Processing Addendum",
        "Layers Cloud",
        "2026-04-01",
        "2028-03-31",
        45,
        0,
        "",
        "processing of customer support records in the European Union",
        "Delaware",
        4,
    ),
    (
        "Consulting Agreement",
        "Apex Advisory",
        "2025-01-01",
        "2026-06-30",
        15,
        10,
        "$4,000",
        "a monthly review of finance operations and controls",
        "Illinois",
        1,
    ),
    (
        "Commercial Lease Agreement",
        "Haven Properties",
        "2026-03-01",
        "2029-02-28",
        90,
        5,
        "$6,200",
        "the monthly lease of Suite 40 at Harbor Plaza",
        "Oregon",
        2,
    ),
]


def build():
    index = []
    for i, (
        title,
        party,
        start,
        end,
        notice,
        due,
        fee,
        scope,
        state,
        years,
    ) in enumerate(SPECS):
        file = f"example-{i + 1}.pdf"
        index.append(dict(file=file, title=title, party=party, start=start, expiry=end))
        payment = f"The monthly fee is {fee}." if i != 2 else f"The annual license fee is {fee}."
        payment += f" The client must pay each undisputed invoice within {due} days of receipt."
        renewal = (
            "The agreement renews automatically for one year unless either party gives written notice of non-renewal at least %d days before expiry."
            % (notice + 15)
            if i in (0, 2)
            else "The agreement does not renew automatically. Both parties must sign a written extension before expiry."
        )
        pages = [
            (
                "Agreement details",
                [
                    (
                        "Parties",
                        f"This agreement is between Cedarworks Inc. and {party}. Both parties agree to the obligations set out below.",
                    ),
                    (
                        "Effective date and term",
                        f"This agreement takes effect on {start} and expires on {end}, unless terminated earlier under section 3.1.",
                    ),
                    (
                        "Scope of work",
                        f"The parties agree to {scope}. Any expansion of the scope requires a written change signed by both parties.",
                    ),
                    (
                        "Payment terms",
                        payment
                        if due
                        else "No fees or payment obligations arise under this agreement. Each party will bear its own costs.",
                    ),
                ],
            ),
            (
                "Safeguards",
                [
                    (
                        "Confidentiality",
                        f"Both parties must keep all non-public information confidential during the agreement and for {years} years after termination. This excludes information already in the public domain.",
                    ),
                    (
                        "Data protection",
                        f"Each party must report a confirmed data breach to the other within {24 + i * 12} hours of discovery and cooperate in remediation.",
                    ),
                    (
                        "Intellectual property",
                        "Each party retains ownership of its pre-existing intellectual property. No rights are transferred by disclosure alone.",
                    ),
                    (
                        "Liability cap",
                        f"Total liability for direct damages is limited to USD {25000 * (i + 1):,}. This limit excludes fraud and willful misconduct.",
                    ),
                ],
            ),
            (
                "Ending the agreement",
                [
                    (
                        "Termination for convenience",
                        f"Either party may terminate this agreement without cause by giving {notice} days of prior written notice to the other party.",
                    ),
                    (
                        "Termination for breach",
                        f"A material breach allows termination if the defaulting party fails to cure it within {7 + i} days of receiving a written demand.",
                    ),
                    ("Renewal", renewal),
                    (
                        "Governing law",
                        f"The laws of the State of {state} govern this agreement. The parties will first attempt to resolve disputes by negotiation.",
                    ),
                ],
            ),
        ]
        c = Canvas(str(ROOT / file), pagesize=(612, 792), invariant=1)
        c.setTitle(title)
        c.setAuthor("ContractIQ • Synthetic examples")
        for n, (header, sections) in enumerate(pages, 1):

            def line(x, y, t, size=11, font="Helvetica", color="#263249"):
                c.setFont(font, size)
                c.setFillColor(HexColor(color))
                c.drawString(x, y, t)

            line(
                54,
                740,
                "CEDARWORKS     /     " + party.upper(),
                9,
                "Helvetica-Bold",
                "#4A54A4",
            )
            line(488, 740, f"DEMO - 0{i + 1}", 9)
            c.setStrokeColor(HexColor("#D8DBEA"))
            c.line(54, 717, 558, 717)
            line(54, 660, title if n == 1 else header, 26, "Times-Bold")
            line(54, 628, header if n == 1 else title, 13, "Helvetica", "#59647A")
            for j, (label, body) in enumerate(sections, 1):
                y = 564 - (j - 1) * 117
                line(54, y, f"{n}.{j}   {label}", 14, "Helvetica-Bold")
                for k, t in enumerate(simpleSplit(body, "Times-Roman", 13, 499)):
                    line(54, y - 25 - k * 18, t, 13, "Times-Roman")
            c.line(54, 77, 558, 77)
            line(
                54,
                52,
                "Fictional agreement for software testing",
                9,
                "Helvetica",
                "#626D87",
            )
            line(508, 52, f"{n} / 3", 9)
            c.showPage()
        c.save()
    (ROOT / "index.json").write_text(json.dumps(index, indent=2) + "\n")


if __name__ == "__main__":
    build()
