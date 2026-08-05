"""SQLite data layer for the broker. Stands in for DynamoDB locally (spec 001)."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

OperationKind = str  # "provision" | "update" | "deprovision"
OperationState = str  # "in progress" | "succeeded" | "failed"
InstanceState = str  # "provisioning" | "active" | "updating" | "deprovisioning" | "deleted" | "failed"


SCHEMA = """
CREATE TABLE IF NOT EXISTS service_instances (
    instance_id        TEXT PRIMARY KEY,
    service_id         TEXT NOT NULL,
    plan_id            TEXT NOT NULL,
    organization_guid  TEXT,
    space_guid         TEXT,
    parameters         TEXT NOT NULL DEFAULT '{}',
    state              TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS service_bindings (
    binding_id   TEXT PRIMARY KEY,
    instance_id  TEXT NOT NULL,
    parameters   TEXT NOT NULL DEFAULT '{}',
    credentials  TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL,
    FOREIGN KEY (instance_id) REFERENCES service_instances(instance_id)
);

CREATE TABLE IF NOT EXISTS operations (
    operation_id  TEXT PRIMARY KEY,
    instance_id   TEXT NOT NULL,
    kind          TEXT NOT NULL,
    state         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    finished_at   TEXT
);

CREATE TABLE IF NOT EXISTS lb_desired_state (
    instance_id  TEXT PRIMARY KEY,
    domains      TEXT NOT NULL,
    clusters     TEXT NOT NULL,
    routes       TEXT NOT NULL,
    revision     INTEGER NOT NULL DEFAULT 0,
    updated_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_operations_instance ON operations(instance_id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thin sqlite3 wrapper. One Database per process; safe for multi-threaded FastAPI use."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.Lock()
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            path, check_same_thread=False, isolation_level=None, timeout=5.0
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        if path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL")
            self._conn.execute("PRAGMA synchronous = NORMAL")
        self._conn.executescript(SCHEMA)

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except Exception:
                self._conn.execute("ROLLBACK")
                raise
            else:
                self._conn.execute("COMMIT")

    def ping(self) -> bool:
        try:
            self._conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    def close(self) -> None:
        self._conn.close()

    # ---------- service_instances ----------

    def get_instance(self, instance_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM service_instances WHERE instance_id = ?", (instance_id,)
        ).fetchone()
        return _row_to_instance(row) if row else None

    def insert_instance(
        self,
        *,
        conn: sqlite3.Connection,
        instance_id: str,
        service_id: str,
        plan_id: str,
        organization_guid: str | None,
        space_guid: str | None,
        parameters: dict[str, Any],
        state: InstanceState,
    ) -> None:
        now = _now()
        conn.execute(
            """
            INSERT INTO service_instances
                (instance_id, service_id, plan_id, organization_guid, space_guid,
                 parameters, state, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (instance_id, service_id, plan_id, organization_guid, space_guid,
             json.dumps(parameters), state, now, now),
        )

    def update_instance(
        self,
        *,
        conn: sqlite3.Connection,
        instance_id: str,
        plan_id: str | None = None,
        parameters: dict[str, Any] | None = None,
        state: InstanceState | None = None,
    ) -> None:
        sets, args = [], []
        if plan_id is not None:
            sets.append("plan_id = ?"); args.append(plan_id)
        if parameters is not None:
            sets.append("parameters = ?"); args.append(json.dumps(parameters))
        if state is not None:
            sets.append("state = ?"); args.append(state)
        sets.append("updated_at = ?"); args.append(_now())
        args.append(instance_id)
        conn.execute(
            f"UPDATE service_instances SET {', '.join(sets)} WHERE instance_id = ?",
            args,
        )

    # ---------- operations ----------

    def insert_operation(
        self,
        *,
        conn: sqlite3.Connection,
        operation_id: str,
        instance_id: str,
        kind: OperationKind,
        description: str = "",
    ) -> None:
        conn.execute(
            """
            INSERT INTO operations (operation_id, instance_id, kind, state, description, created_at)
            VALUES (?, ?, ?, 'in progress', ?, ?)
            """,
            (operation_id, instance_id, kind, description, _now()),
        )

    def get_operation(self, operation_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM operations WHERE operation_id = ?", (operation_id,)
        ).fetchone()
        return dict(row) if row else None

    def latest_operation_for(self, instance_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM operations WHERE instance_id = ? ORDER BY created_at DESC LIMIT 1",
            (instance_id,),
        ).fetchone()
        return dict(row) if row else None

    def finish_operation(
        self,
        *,
        operation_id: str,
        state: OperationState,
        description: str = "",
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE operations
                SET state = ?, description = ?, finished_at = ?
                WHERE operation_id = ?
                """,
                (state, description, _now(), operation_id),
            )

    def delete_operation(self, *, conn: sqlite3.Connection, operation_id: str) -> None:
        conn.execute("DELETE FROM operations WHERE operation_id = ?", (operation_id,))

    # ---------- bindings ----------

    def insert_binding(
        self,
        *,
        binding_id: str,
        instance_id: str,
        parameters: dict[str, Any],
        credentials: dict[str, Any],
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO service_bindings (binding_id, instance_id, parameters, credentials, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (binding_id, instance_id, json.dumps(parameters), json.dumps(credentials), _now()),
            )

    def get_binding(self, binding_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM service_bindings WHERE binding_id = ?", (binding_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["parameters"] = json.loads(d["parameters"])
        d["credentials"] = json.loads(d["credentials"])
        return d

    def delete_binding(self, binding_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM service_bindings WHERE binding_id = ?", (binding_id,)
            )
            return cur.rowcount > 0

    # ---------- lb_desired_state ----------

    def upsert_desired_state(
        self,
        *,
        instance_id: str,
        domains: list[str],
        clusters: list[dict[str, Any]],
        routes: list[dict[str, Any]],
    ) -> int:
        """Insert or update lb_desired_state, bumping revision. Returns new revision."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT revision FROM lb_desired_state WHERE instance_id = ?",
                    (instance_id,),
                ).fetchone()
                new_rev = (row["revision"] if row else 0) + 1
                self._conn.execute(
                    """
                    INSERT INTO lb_desired_state (instance_id, domains, clusters, routes, revision, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(instance_id) DO UPDATE SET
                        domains = excluded.domains,
                        clusters = excluded.clusters,
                        routes = excluded.routes,
                        revision = excluded.revision,
                        updated_at = excluded.updated_at
                    """,
                    (
                        instance_id,
                        json.dumps(domains),
                        json.dumps(clusters),
                        json.dumps(routes),
                        new_rev,
                        _now(),
                    ),
                )
                self._conn.execute("COMMIT")
                return new_rev
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def get_desired_state(self, instance_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM lb_desired_state WHERE instance_id = ?", (instance_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["domains"] = json.loads(d["domains"])
        d["clusters"] = json.loads(d["clusters"])
        d["routes"] = json.loads(d["routes"])
        return d

    def delete_desired_state(self, instance_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "DELETE FROM lb_desired_state WHERE instance_id = ?", (instance_id,)
            )


def _row_to_instance(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["parameters"] = json.loads(d["parameters"])
    return d
