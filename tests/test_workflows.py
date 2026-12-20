import io
import secrets
import time

import pymupdf
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from backend import answer
from backend.extract import extract
from backend.main import app


def make_pdf(txt):
    out = io.BytesIO()
    doc = canvas.Canvas(out)
    doc.drawString(42, 680, "7.2   Payment terms")
    doc.drawString(42, 650, txt)
    doc.save()
    return out.getvalue()


def upload(c, raw, previous=""):
    return c.post(
        "/api/contracts",
        files={"file": ("test.pdf", raw, "application/pdf")},
        data={"previous": previous},
    )


def wait(c, key):
    for _ in range(250):
        item = c.get("/api/contracts/" + key).json()
        if item["state"] in ["ready", "failed"]:
            return item
        time.sleep(0.1)
    pytest.fail("job timed out")


def ask(c, doc, q="What are the payment terms?", **kw):
    return c.post("/api/ask", json={"ids": [doc["id"]], "question": q, **kw})


def test_csrf_and_auth(client):
    with TestClient(app) as other:
        assert other.get("/api/contracts").status_code == 401
        assert other.post("/api/auth/session").status_code == 403


def test_registration_rotation_and_login(client, docs, monkeypatch):
    monkeypatch.setattr("backend.main.TEMPORARY", False)
    credentials = {"email": secrets.token_hex(7) + "@test.example", "password": "testing-92833"}
    assert client.post("/api/auth/register", json=credentials).status_code == 200
    token = client.cookies.get("ciq")
    assert client.post("/api/auth/logout").is_success
    client.cookies.set("ciq", token)
    assert client.get("/api/contracts").status_code == 401
    client.cookies.clear()
    assert (
        client.post("/api/auth/login", json={**credentials, "password": "bad-password"}).status_code
        == 401
    )
    assert client.post("/api/auth/login", json=credentials).is_success
    assert client.get("/api/contracts").json()[0]["id"] == docs[0]["id"]


def test_isolation(client, docs):
    with TestClient(app, headers={"X-ContractIQ": "1"}) as other:
        other.post("/api/auth/session")
        path = "/api/contracts/" + docs[0]["id"]
        assert other.get(path + "/file").status_code == 404
        assert other.delete(path).status_code == 404
        assert ask(other, docs[0]).status_code == 404
        assert (
            other.post("/api/compare", json={"ids": [d["id"] for d in docs[:2]]}).status_code == 404
        )
        assert other.get("/api/history").json() == []


def test_upload_version_citation_and_deletion(client):
    raw = make_pdf("Invoices are payable within 47 days of receipt.")
    d = upload(client, raw).json()
    doc = wait(client, d["id"])
    assert doc["state"] == "ready", doc
    assert upload(client, raw).status_code == 409
    path = "/api/contracts/" + doc["id"]
    assert client.get(path + "/file").content == raw
    new = wait(
        client,
        upload(client, make_pdf("Invoices are payable within 60 days."), doc["id"]).json()["id"],
    )
    assert new["family"] == doc["family"] and new["version"] == 2
    assert "47" in ask(client, doc).json()["sources"][0]["quote"]
    assert "60" in ask(client, new).json()["sources"][0]["quote"]
    assert len(client.get("/api/history").json()) == 2
    assert client.delete(path).is_success
    assert client.get(path + "/file").status_code == 404
    assert len(client.get("/api/history").json()) == 1
    assert client.delete("/api/history").is_success
    assert not client.get("/api/history").json()


def test_failure_paths(client, docs):
    assert upload(client, b"Hello").status_code == 415
    key = upload(client, b"%PDF-damaged").json()["id"]
    assert wait(client, key)["state"] == "failed"
    assert ask(client, {"id": key}).status_code == 409
    assert client.post(f"/api/contracts/{key}/retry").is_success
    assert wait(client, key)["state"] == "failed"
    assert (
        client.patch(
            "/api/contracts/" + docs[0]["id"], json={"title": "New", "expiry": "1234"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/contracts/" + docs[0]["id"], json={"title": "New", "expiry": "2030-01-15"}
        ).json()["title"]
        == "New"
    )


def test_compare_and_summary(client, docs):
    res = client.post("/api/compare", json={"ids": [docs[0]["id"], docs[1]["id"]]}).json()
    assert len(res) == 9
    assert [s["clause"] for s in res[1]["sources"]] == ["3.1", "3.1"]
    assert not res[1]["same"]
    assert {s["page"] for s in ask(client, docs[0], summary=True).json()["sources"]} == {1, 2, 3}


def test_cited_answer(client, docs):
    r = ask(client, docs[0], "What is the termination notice period?").json()
    s = r["sources"][0]
    assert s["page"] == 3 and s["clause"] == "3.1" and "30 days" in s["quote"]
    assert all(0 <= x <= 1 for x in s["box"])
    assert ask(client, docs[0], "What is the cafeteria menu?").json()["sources"] == []
    assert ask(client, docs[0], "Explain section 15.9").json()["sources"] == []
    assert (
        ask(client, docs[0], "Explain section 2.4").json()["sources"][0]["heading"]
        == "Liability cap"
    )


def test_model_guard(client, docs, monkeypatch):
    assert ask(client, docs[0], ai=True).status_code == 409
    monkeypatch.setattr("backend.main.DEMO", False)  # Optional self-hosted mode.
    monkeypatch.setenv("OPENAI_API_KEY", "test")

    def broken(*args):
        raise TimeoutError

    monkeypatch.setattr(answer, "synthesize", broken)
    result = ask(client, docs[0], ai=True).json()
    assert result["mode"] == "Extracts" and "unavailable" in result["note"]


def test_source_allowlist():
    sources = [{"id": "a", "quote": "Pay within 30 days."}]
    valid = answer.Assertion(claim="Pay in 30 days.", source_id="a", quote="within 30 days")
    output = answer.Synthesis(
        assertions=[
            valid,
            valid.model_copy(update={"source_id": "invented"}),
            valid.model_copy(update={"quote": "fabricated"}),
            valid.model_copy(update={"claim": "Pay in 60 days"}),
            valid.model_copy(update={"claim": "Pay in 3 days"}),
        ]
    )
    assert len(answer.verify(output, sources)) == 1


def test_ocr():
    import shutil

    if not shutil.which("tesseract"):
        pytest.skip("install Tesseract OCR")
    with (
        pymupdf.open() as scan,
        pymupdf.open(
            stream=make_pdf("Invoices are payable within 47 days of receipt."), filetype="pdf"
        ) as original,
    ):
        png = original[0].get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes()
        page = scan.new_page()
        page.insert_image(page.rect, stream=png)
        count, rows = extract(scan.tobytes())
    assert count == 1 and "47" in str(rows)


def test_topic_is_not_evidence(client, docs):
    for q in ("Which penalties apply to late payments?", "What is the insurance limit for damage?"):
        assert not ask(client, docs[0], q).json()["sources"]
    supported = wait(
        client,
        upload(client, make_pdf("A late fee of 2% applies on overdue invoices.")).json()["id"],
    )
    assert ask(client, supported, "Which penalties apply to late payments?").json()["sources"]


def test_structured_response(client, docs, monkeypatch):
    import json
    from types import SimpleNamespace

    from openai.resources.responses import Responses

    def mock_parse(self, **kwargs):
        assert kwargs["store"] is False
        passage = json.loads(kwargs["input"])["passages"][0]
        assert "30 days" in passage["text"]
        match = answer.Assertion(
            claim="The payment deadline is 30 days.",
            quote="within 30 days",
            source_id=passage["source_id"],
        )
        return SimpleNamespace(output_parsed=answer.Synthesis(assertions=[match]))

    monkeypatch.setattr("backend.main.DEMO", False)  # Optional self-hosted mode.
    monkeypatch.setenv("OPENAI_API_KEY", "mock-only")
    monkeypatch.setattr(Responses, "parse", mock_parse)
    payload = ask(client, docs[0], ai=True).json()
    assert payload["mode"] == "AI answer" and payload["sources"][0]["clause"] == "1.4"


def test_demo_disables_external_calls_and_limits_uploads(client, docs, monkeypatch):
    from backend import main

    monkeypatch.setattr(main, "DEMO", True)
    monkeypatch.setattr(main, "MAX_MB", 3)
    monkeypatch.setattr(main, "MAX_VERSIONS", 6)
    monkeypatch.setenv("OPENAI_API_KEY", "unused-for-test")
    profile = client.post("/api/auth/session").json()
    assert profile["demo"] and not profile["ai"]
    assert profile["limits"]["mb"] == 3
    assert ask(client, docs[0], ai=True).status_code == 409
    assert upload(client, b"%PDF-" + bytes(3 * 1024**2)).status_code == 413
    assert upload(client, make_pdf("Invoices are due immediately.")).status_code == 409


def test_storage_failure_does_not_create_a_contract(client, docs, monkeypatch):
    from backend import storage

    def unavailable(*_):
        raise OSError("private storage diagnostic")

    monkeypatch.setattr(storage, "put", unavailable)
    response = upload(client, make_pdf("A stored file should be accessible."))
    assert response.status_code == 503 and "diagnostic" not in response.text
    assert client.get("/api/contracts").json() == docs


def test_temporary_guest_only(client, monkeypatch):
    monkeypatch.setattr("backend.main.TEMPORARY", True)
    profile = client.post("/api/auth/session").json()
    assert profile["temporary"]
    credentials = {"email": "test@example.com", "password": "temporary-only"}
    for path in ("register", "login"):
        assert client.post("/api/auth/" + path, json=credentials).status_code == 403
    assert len(client.get("/api/contracts").json()) == 6


def test_hosted_accounts_and_storage(client, monkeypatch):
    """New browsers can recover account data, but guests cannot access it."""
    from backend import main, storage

    class PrivateBucket:
        def __init__(self):
            self.files = {}

        def put_object(self, Bucket, Key, Body, ContentType):
            assert ContentType == "application/pdf"
            self.files[Key] = Body

        def get_object(self, Bucket, Key):
            return {"Body": io.BytesIO(self.files[Key])}

        def delete_object(self, Bucket, Key):
            del self.files[Key]

    bucket = PrivateBucket()
    monkeypatch.setattr(main, "HOSTED", True)
    monkeypatch.setattr(main, "TEMPORARY", False)
    monkeypatch.setattr(storage, "BUCKET", "test-files")
    monkeypatch.setattr(storage, "client", lambda: bucket)
    raw = make_pdf("Invoice payment is due within 37 days.")
    assert upload(client, raw).status_code == 403
    credentials = {
        "email": secrets.token_hex(9) + "@example.test",
        "password": secrets.token_hex(18),
    }
    assert client.post("/api/auth/register", json=credentials).is_success
    doc = wait(client, upload(client, raw).json()["id"])
    assert doc["state"] == "ready" and doc["id"] in bucket.files
    assert "37 days" in ask(client, doc).json()["sources"][0]["quote"]
    path = "/api/contracts/" + doc["id"]
    with TestClient(app, headers={"X-ContractIQ": "1"}) as other:
        other.post("/api/auth/session")
        assert other.get(path + "/file").status_code == 404
        assert other.get("/api/history").json() == []
        assert other.post("/api/auth/login", json=credentials).is_success
        assert other.get(path + "/file").content == raw
        assert other.get("/api/history").json()[0]["ids"] == [doc["id"]]
        assert other.delete(path).is_success
        assert not bucket.files
        assert not other.get("/api/history").json()


def test_expired_guest_cannot_recover_history(client, docs, monkeypatch):
    from datetime import timedelta

    import jwt

    from backend import main
    from backend.db import Session, User, now

    monkeypatch.setattr(main, "HOSTED", True)
    old = jwt.decode(client.cookies["ciq"], main.SECRET, algorithms=["HS256"])["sub"]
    assert ask(client, docs[0]).is_success
    with Session() as db:
        db.get(User, old).created = now() - timedelta(days=8)
        db.commit()
    assert client.post("/api/auth/session").is_success
    assert client.get("/api/history").json() == []
    with Session() as db:
        assert db.get(User, old) is None


def test_review_values_and_pages(client, docs):
    fields = ask(client, docs[0], "Extract contract information").json()["sources"]
    values = {s["claim"]: s["page"] for s in fields}
    assert values["Effective date · 2026-02-01"] == 1
    assert values["Fee · $12,000"] == 1
    assert values["Liability limit · USD 25,000"] == 2
    assert values["Notice · 30 days"] == 3
    assert values["Non-renewal notice · 45 days before expiry"] == 3
    risks = ask(client, docs[0], "Screen contract risks").json()["sources"]
    assert len(risks) == 1 and risks[0]["page"] == 3
    assert "Automatic renewal" in risks[0]["claim"] and "45 days" in risks[0]["quote"]


def test_negative_risk_wording(client):
    raw = make_pdf("No automatic renewal. No late fees. Liability is capped at $250.")
    doc = wait(client, upload(client, raw).json()["id"])
    assert ask(client, doc, "Screen contract risks").json()["sources"] == []


def test_semantic_review(monkeypatch):
    from types import SimpleNamespace

    import numpy as np

    from backend import review

    monkeypatch.setattr(review, "prototypes", lambda: np.eye(len(review.RISKS)))
    row = SimpleNamespace(body="The term rolls over each year.", embedding=[0, 1, 0, 0, 0, 0])
    hits, note = review.screen([row], "minilm")
    assert "MiniLM" in note and hits[0][0] is row
    assert "Possible related passage · Automatic renewal" in hits[0][1]


def test_follow_up(client, docs):
    first = ask(client, docs[0]).json()
    second = ask(client, docs[0], "When is it due?", parent=first["id"]).json()
    assert "Payment terms" in second["search_query"]
    assert "30 days" in second["sources"][0]["claim"]
    assert ask(client, docs[1], "When?", parent=first["id"]).status_code == 404
    assert ask(client, docs[0], "When?", parent="missing").status_code == 404
    change = ask(client, docs[0], "What about confidentiality?", parent=first["id"]).json()
    assert "search_query" not in change and change["sources"][0]["heading"] == "Confidentiality"


def test_redline(client, docs):
    a, b = docs[0]["id"], docs[2]["id"]
    rows = client.post("/api/redline", json={"ids": [a, b]}).json()
    row = next(r for r in rows if r["sources"][0] and r["sources"][0]["clause"] == "3.1")
    assert row["kind"] == "Edited"
    assert ["delete", "30"] in row["parts"] and ["insert", "60"] in row["parts"]
    assert client.post("/api/redline", json={"ids": [a, a]}).status_code == 422
    assert client.post("/api/redline", json={"ids": [a, "missing"]}).status_code == 404


def test_word_changes():
    from backend.redline import changes

    for a, b in [("", "new"), ("old", ""), ("fee: $12,500.00", "fee: $13,000.00"), ("a b", "a  b")]:
        result = changes(a, b)
        assert "".join(v for k, v in result if k != "insert") == a
        assert "".join(v for k, v in result if k != "delete") == b
