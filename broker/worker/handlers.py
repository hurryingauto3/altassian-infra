"""Task handlers. Each writes/clears `lb_desired_state` and marks the operation done."""
from __future__ import annotations

import logging
import time
from typing import Any

from app.db import Database

logger = logging.getLogger("broker.worker")


def _clusters_for(parameters: dict[str, Any]) -> list[dict[str, Any]]:
    """Project the dev-facing parameters into a cluster shape spec 002 can consume."""
    upstream = parameters.get("upstream") or {}
    clusters_by_name: dict[str, dict[str, Any]] = {}
    for route in parameters.get("routes") or []:
        name = route["cluster"]
        clusters_by_name.setdefault(name, {
            "name": name,
            "endpoints": [{"host": upstream.get("host"), "port": upstream.get("port")}],
        })
    return list(clusters_by_name.values())


def handle(*, db: Database, message: dict[str, Any], simulate_latency_ms: int) -> None:
    """Process a single queue message. Idempotent on operation_id."""
    op_id = message["operation_id"]
    instance_id = message["instance_id"]
    kind = message["kind"]

    op = db.get_operation(op_id)
    if op is None:
        logger.warning("operation %s missing from DB; skipping", op_id)
        return
    if op["state"] != "in progress":
        logger.info("operation %s already %s; skipping (idempotent)", op_id, op["state"])
        return

    logger.info("processing op=%s instance=%s kind=%s", op_id, instance_id, kind)
    if simulate_latency_ms > 0:
        time.sleep(simulate_latency_ms / 1000.0)

    try:
        if kind == "provision":
            _apply_desired_state(db, instance_id, message["parameters"])
            with db.tx() as conn:
                db.update_instance(conn=conn, instance_id=instance_id, state="active")
            db.finish_operation(
                operation_id=op_id, state="succeeded", description="provisioned"
            )

        elif kind == "update":
            _apply_desired_state(db, instance_id, message["parameters"])
            with db.tx() as conn:
                db.update_instance(conn=conn, instance_id=instance_id, state="active")
            db.finish_operation(
                operation_id=op_id, state="succeeded", description="updated"
            )

        elif kind == "deprovision":
            db.delete_desired_state(instance_id)
            with db.tx() as conn:
                db.update_instance(conn=conn, instance_id=instance_id, state="deleted")
            db.finish_operation(
                operation_id=op_id, state="succeeded", description="deprovisioned"
            )

        else:
            raise ValueError(f"unknown kind {kind!r}")

    except Exception as e:
        logger.exception("operation %s failed", op_id)
        db.finish_operation(
            operation_id=op_id, state="failed", description=f"{type(e).__name__}: {e}"
        )
        with db.tx() as conn:
            db.update_instance(conn=conn, instance_id=instance_id, state="failed")


def _apply_desired_state(db: Database, instance_id: str, parameters: dict[str, Any]) -> int:
    domains = parameters.get("domains") or []
    routes = parameters.get("routes") or []
    clusters = _clusters_for(parameters)
    return db.upsert_desired_state(
        instance_id=instance_id, domains=domains, clusters=clusters, routes=routes
    )
