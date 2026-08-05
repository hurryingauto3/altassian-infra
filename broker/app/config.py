"""Process-wide config sourced from env. See spec 001 §Configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_url: str
    queue_url: str
    queue_key: str
    api_version: str
    auth_user: str
    auth_pass: str
    catalog_file: Path
    worker_poll_timeout: int
    worker_simulate_latency_ms: int

    @property
    def db_path(self) -> str:
        prefix = "sqlite:///"
        if self.db_url.startswith(prefix):
            return self.db_url[len(prefix):]
        return self.db_url


def load() -> Settings:
    return Settings(
        db_url=os.environ.get("BROKER_DB_URL", "sqlite:////data/broker.db"),
        queue_url=os.environ.get("BROKER_QUEUE_URL", "redis://redis:6379/0"),
        queue_key=os.environ.get("BROKER_QUEUE_KEY", "osb:tasks"),
        api_version=os.environ.get("BROKER_API_VERSION", "2.16"),
        auth_user=os.environ.get("BROKER_AUTH_USER", "broker"),
        auth_pass=os.environ.get("BROKER_AUTH_PASS", "broker"),
        catalog_file=Path(os.environ.get("BROKER_CATALOG_FILE", "/app/catalog.yaml")),
        worker_poll_timeout=int(os.environ.get("WORKER_POLL_TIMEOUT", "5")),
        worker_simulate_latency_ms=int(os.environ.get("WORKER_SIMULATE_LATENCY_MS", "1500")),
    )
