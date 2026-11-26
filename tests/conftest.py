"""Pytest fixtures and configuration."""

import os
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app

# Deterministic test key
TEST_MASTER_KEY = Fernet.generate_key().decode("utf-8")


@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch):
    """Set safe test environment variables."""
    monkeypatch.setenv("MASTER_ENCRYPTION_KEY", TEST_MASTER_KEY)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("STORAGE_DIR", "./outputs_test")

    # Clear lru_cache for settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def master_key() -> str:
    """Provide valid Fernet master key for tests."""
    return TEST_MASTER_KEY


@pytest.fixture
def client() -> TestClient:
    """FastAPI TestClient instance."""
    return TestClient(app)
