import hashlib
import io
import math
import os
import sys
import tempfile

os.environ.setdefault("RAG_DATA_DIR", tempfile.mkdtemp())
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

import pytest

import analytics
import config
import security
import vector_store
from app import app
from text_utils import content_terms


class WordHashEmbedding:
    """Offline stand-in for the embedding model, so these tests need no model download."""

    def __call__(self, texts):
        vectors = []
        for text in texts:
            v = [0.0] * 384
            for word in content_terms(text):
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % 384] += 1
            norm = math.sqrt(sum(x * x for x in v)) or 1
            vectors.append([x / norm for x in v])
        return vectors


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(analytics, "DB_PATH", str(tmp_path / "analytics.db"))
    analytics.create_tables()
    monkeypatch.setattr(vector_store, "embedding_model", WordHashEmbedding())
    security.reset_rate_limits()
    return app.test_client()


def test_health(client):
    body = client.get("/api/health").get_json()
    assert body["status"] == "ok" and body["version"] == config.APP_VERSION
    assert {"documents", "chunks", "llm_configured", "admin_protected"} <= set(body)


def test_admin_token_protects_analytics_and_uploads(client, monkeypatch):
    monkeypatch.setattr(config, "ADMIN_TOKEN", "secret")
    assert client.get("/api/analytics/overview").status_code == 401
    assert client.get("/api/analytics/overview", headers={"X-Admin-Token": "wrong"}).status_code == 401
    assert client.get("/api/analytics/overview", headers={"Authorization": "Bearer secret"}).status_code == 200
    assert client.post("/api/upload").status_code == 401
    assert client.delete("/api/documents/abc").status_code == 401
    assert client.get("/api/health").get_json()["admin_protected"] is True
    assert client.get("/api/admin/check").get_json() == {"protected": True, "authorized": False}


def test_analytics_open_when_no_token_is_set(client, monkeypatch):
    monkeypatch.setattr(config, "ADMIN_TOKEN", "")
    assert client.get("/api/analytics/overview").status_code == 200


def test_overview_filters_and_export(client):
    overview = client.get("/api/analytics/overview?period=7d&domain=hr_policy").get_json()
    assert {"summary", "trend", "by_type", "by_domain", "themes", "frequent", "gaps", "voice"} <= set(overview)
    assert client.get("/api/analytics/group?by=bogus").status_code == 400
    assert client.get("/api/analytics/queries?limit=5").get_json() == {"total": 0, "items": []}
    assert client.get("/api/analytics/queries/missing").status_code == 404
    export = client.get("/api/analytics/export")
    assert export.mimetype == "text/csv" and export.get_data(as_text=True).startswith("created_at")


def test_voice_events_are_validated_and_summarised(client):
    assert client.post("/api/analytics/voice-event", json={"event": "nonsense"}).status_code == 400
    ok = client.post("/api/analytics/voice-event", json={"event": "success", "lang": "en-IN", "confidence": 0.8})
    assert ok.status_code == 200
    client.post("/api/analytics/voice-event", json={"event": "error", "error_code": "network"})
    voice = client.get("/api/analytics/overview").get_json()["voice"]
    assert voice["total"] == 2 and voice["errors"] == {"network": 1}


def test_ask_is_rate_limited_and_validates_input(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MIN", 2)
    assert client.post("/api/ask", json={"question": ""}).get_json()["answer"] == "Please type a question."
    client.post("/api/ask", json={"question": ""})
    blocked = client.post("/api/ask", json={"question": ""})
    assert blocked.status_code == 429 and "Retry-After" in blocked.headers
    assert client.post("/api/search", json={}).status_code == 400


def test_empty_question_is_not_recorded(client):
    client.post("/api/ask", json={"question": "   "})
    assert analytics.summary()["questions"] == 0


def test_upload_ask_records_analytics_and_delete(client):
    text = (b"RETURNS POLICY\nCustomers may return unopened parcels within 14 days of delivery. "
            b"Refunds are issued to the original payment method within 5 business days.\n")
    before = vector_store.count()
    upload = client.post("/api/upload", data={"domain": "Test Domain!", "files": (io.BytesIO(text), "returns.txt")})
    result = upload.get_json()[0]
    assert result["ok"] and result["domain"] == "test_domain"

    reply = client.post("/api/ask", json={"question": "How many days to return unopened parcels?",
                                          "input_mode": "voice", "min_score": 0.1}).get_json()
    assert reply["latency_ms"] > 0 and reply["analytics"]["ids"]
    row = analytics.list_queries()["items"][0]
    assert row["input_mode"] == "voice" and row["id"] == reply["analytics"]["ids"][0]

    assert client.delete(f"/api/documents/{result['id']}").status_code == 200
    assert vector_store.count() == before
    assert client.delete(f"/api/documents/{result['id']}").status_code == 404


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/api/nothing")
    assert response.status_code == 404 and response.get_json()["error"]
