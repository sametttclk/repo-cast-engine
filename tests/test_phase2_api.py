"""Integration tests for Phase 2 API endpoints (/generate & /download)."""

import os
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.models.job import Job, JobStatus
from app.services.job_manager import job_manager


def test_jobs_generate_endpoint(client: TestClient):
    """Test POST /api/v1/jobs/generate accepts multipart form data and dispatches job."""
    with patch.object(job_manager, "_run_full_pipeline_phase2", new_callable=AsyncMock):
        response = client.post(
            "/api/v1/jobs/generate",
            data={
                "repo_url": "https://github.com/sametttclk/repo-cast-engine",
                "target_duration_sec": 60,
                "language": "en",
            },
            headers={
                "X-Colab-Worker-Url": "https://active-colab.trycloudflare.com",
                "X-Worker-Secret": "secret_abc_123",
            },
        )
        assert response.status_code == 202
        data = response.json()

        assert "job_id" in data
        assert data["repo_url"] == "https://github.com/sametttclk/repo-cast-engine"
        assert data["status"] in ["PENDING", "ANALYZING"]


def test_download_endpoint_not_completed(client: TestClient):
    """Test GET /api/v1/jobs/{job_id}/download returns 400 when job is not COMPLETED."""
    resp = client.post(
        "/api/v1/jobs/analyze",
        json={"repo_url": "https://github.com/sametttclk/repo-cast-engine"},
    )
    job_id = resp.json()["job_id"]

    download_resp = client.get(f"/api/v1/jobs/{job_id}/download")
    assert download_resp.status_code == 400
    assert "not ready for download" in download_resp.json()["detail"].lower()


def test_download_endpoint_completed_success(client: TestClient, tmp_path):
    """Test GET /api/v1/jobs/{job_id}/download streams video file when COMPLETED."""
    dummy_video_path = str(tmp_path / "promo.mp4")
    with open(dummy_video_path, "wb") as f:
        f.write(b"fake_mp4_video_bytes_header")

    # Manually register completed job
    job = Job(
        repo_url="https://github.com/sametttclk/repo-cast-engine",
        status=JobStatus.COMPLETED,
        output_video_path=dummy_video_path,
        download_url="/api/v1/jobs/fake-id/download",
    )
    job_manager._jobs[job.job_id] = job

    download_resp = client.get(f"/api/v1/jobs/{job.job_id}/download")
    assert download_resp.status_code == 200
    assert download_resp.headers["content-type"] == "video/mp4"
    assert download_resp.content == b"fake_mp4_video_bytes_header"
