"""Integration tests for FastAPI endpoints."""

from fastapi.testclient import TestClient
from app.core.security import KeyManager


def test_health_endpoint(client: TestClient):
    """Test GET /api/v1/health returns healthy and expected structure."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "healthy"
    assert data["service"] == "repo-cast-engine"
    assert "security" in data
    assert data["security"]["encryption_cipher_ready"] is True
    assert "providers" in data
    assert data["providers"]["llm"]["provider"] == "google-gemini"


def test_keys_encrypt_and_validate_endpoints(client: TestClient, master_key: str):
    """Test POST /api/v1/keys/encrypt and GET /api/v1/keys/validate."""
    raw_key = "AIzaSyTestKey1234567890"

    # Test encryption endpoint
    encrypt_resp = client.post(
        "/api/v1/keys/encrypt",
        json={"raw_key": raw_key, "key_name": "test_gemini"},
    )
    assert encrypt_resp.status_code == 200
    payload = encrypt_resp.json()

    assert "encrypted_token" in payload
    assert payload["encrypted_token"] != raw_key
    assert payload["masked_key"] == "AIza***7890"

    # Verify token can be decrypted by KeyManager
    decrypted = KeyManager.decrypt_secret(payload["encrypted_token"], master_key=master_key)
    assert decrypted == raw_key

    # Test validate endpoint
    val_resp = client.get("/api/v1/keys/validate")
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    assert val_data["encryption_available"] is True


def test_jobs_analyze_and_get_job(client: TestClient):
    """Test POST /api/v1/jobs/analyze and GET /api/v1/jobs/{job_id}."""
    resp = client.post(
        "/api/v1/jobs/analyze",
        json={
            "repo_url": "https://github.com/sametttclk/repo-cast-engine",
            "target_duration_sec": 60,
            "language": "en",
        },
    )
    assert resp.status_code == 202
    data = resp.json()

    job_id = data["job_id"]
    assert job_id is not None
    assert data["status"] in ["PENDING", "ANALYZING", "SCRIPTED"]

    # Poll status
    status_resp = client.get(f"/api/v1/jobs/{job_id}")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["job_id"] == job_id
    assert status_data["repo_url"] == "https://github.com/sametttclk/repo-cast-engine"


def test_jobs_get_nonexistent_job_returns_404(client: TestClient):
    """Test querying non-existent job ID returns 404."""
    resp = client.get("/api/v1/jobs/non-existent-uuid")
    assert resp.status_code == 404
