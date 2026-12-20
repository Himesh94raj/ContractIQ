import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Tests may only use explicitly supplied disposable services.
scratch = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = os.getenv("TEST_DATA_DIR", scratch.name)
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "sqlite:///" + str(Path(scratch.name) / "tests.sqlite3")
)
os.environ["EMBEDDER"] = os.getenv("TEST_ENCODER", "offline")
os.environ["REDIS_URL"] = os.getenv("TEST_REDIS_URL", "")
os.environ["S3_BUCKET"] = os.environ["OPENAI_API_KEY"] = ""
os.environ["JWT_SECRET"] = "test-secret-for-disposable-accounts-only"
os.environ["SECURE_COOKIE"] = "0"
os.environ["HOSTED_WORKSPACE"] = "0"
from backend.main import app, buckets  # noqa: E402


@pytest.fixture
def client():
    buckets.clear()
    with TestClient(app, headers={"X-ContractIQ": "1"}) as c:
        assert c.post("/api/auth/session").status_code == 200
        yield c


@pytest.fixture
def docs(client):
    return client.get("/api/contracts").json()
