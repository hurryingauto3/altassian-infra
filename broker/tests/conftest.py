"""Shared fixtures: in-memory sqlite + fakeredis + a TestClient over the broker app."""
from __future__ import annotations

import base64
from pathlib import Path

import fakeredis
import pytest
import yaml
from fastapi.testclient import TestClient

from app import config as app_config
from app.db import Database
from app.main import create_app
from app.queue import Queue


REPO_BROKER = Path(__file__).resolve().parents[1]


@pytest.fixture
def settings(tmp_path) -> app_config.Settings:
    return app_config.Settings(
        db_url=f"sqlite:///{tmp_path / 'broker.db'}",
        queue_url="redis://test/0",
        queue_key="osb:tasks",
        api_version="2.16",
        auth_user="broker",
        auth_pass="broker",
        catalog_file=REPO_BROKER / "catalog.yaml",
        worker_poll_timeout=1,
        worker_simulate_latency_ms=0,
    )


@pytest.fixture
def db(settings) -> Database:
    d = Database(settings.db_path)
    yield d
    d.close()


@pytest.fixture
def fake_redis():
    return fakeredis.FakeRedis(decode_responses=True)


@pytest.fixture
def queue(settings, fake_redis) -> Queue:
    q = Queue(settings.queue_url, settings.queue_key, client=fake_redis)
    yield q
    q.close()


@pytest.fixture
def catalog(settings) -> dict:
    return yaml.safe_load(settings.catalog_file.read_text())


@pytest.fixture
def app(settings, db, queue, catalog):
    """A fresh FastAPI app whose lifespan is bypassed; state is set directly."""
    a = create_app()
    # Override the empty lifespan-initialised state with our fixtures.
    a.state.settings = settings
    a.state.db = db
    a.state.queue = queue
    a.state.catalog = catalog
    # Disable the real lifespan so TestClient doesn't try to re-init state from /app/catalog.yaml.
    a.router.lifespan_context = _noop_lifespan
    return a


from contextlib import asynccontextmanager


@asynccontextmanager
async def _noop_lifespan(app):
    yield


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth_header() -> dict[str, str]:
    creds = base64.b64encode(b"broker:broker").decode()
    return {"Authorization": f"Basic {creds}"}


@pytest.fixture
def osb_headers(auth_header) -> dict[str, str]:
    return {**auth_header, "X-Broker-API-Version": "2.16"}


@pytest.fixture
def provision_body() -> dict:
    return {
        "service_id": "lb-service",
        "plan_id": "standard",
        "organization_guid": "org-1",
        "space_guid": "space-1",
        "parameters": {
            "domains": ["app.example.test"],
            "upstream": {"host": "backend", "port": 8080},
            "routes": [{"match_prefix": "/", "cluster": "app-cluster"}],
        },
    }
