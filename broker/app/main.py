"""FastAPI entry point. Wires settings, DB, queue, catalog into app.state via lifespan."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

import yaml
from fastapi import Depends, FastAPI, status
from fastapi.responses import JSONResponse

from . import config
from .api import bindings, catalog, instances
from .db import Database
from .deps import get_db, get_queue, get_settings
from .queue import Queue


def _load_catalog(path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or "services" not in data:
        raise RuntimeError(f"catalog file {path} missing top-level 'services' key")
    return data


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = config.load()
    app.state.settings = settings
    app.state.db = Database(settings.db_path)
    app.state.queue = Queue(settings.queue_url, settings.queue_key)
    app.state.catalog = _load_catalog(settings.catalog_file)
    try:
        yield
    finally:
        app.state.queue.close()
        app.state.db.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title="altassian-infra Open Service Broker",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(catalog.router)
    app.include_router(instances.router)
    app.include_router(bindings.router)

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    def readyz(
        db: Annotated[Database, Depends(get_db)],
        queue: Annotated[Queue, Depends(get_queue)],
    ):
        db_ok = db.ping()
        queue_ok = queue.ping()
        if db_ok and queue_ok:
            return {"db": "ok", "queue": "ok"}
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"db": "ok" if db_ok else "down", "queue": "ok" if queue_ok else "down"},
        )

    return app


app = create_app()
