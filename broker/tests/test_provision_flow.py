"""End-to-end-ish test: PUT -> worker handles -> last_operation succeeded + lb_desired_state row."""
from __future__ import annotations

import json

from worker.handlers import handle


def test_provision_returns_202_with_operation(client, osb_headers, provision_body):
    r = client.put(
        "/v2/service_instances/i1?accepts_incomplete=true",
        headers=osb_headers,
        json=provision_body,
    )
    assert r.status_code == 202, r.text
    assert r.json()["operation"].startswith("op-")


def test_provision_without_accepts_incomplete_is_422_async_required(client, osb_headers, provision_body):
    r = client.put(
        "/v2/service_instances/i2",
        headers=osb_headers,
        json=provision_body,
    )
    assert r.status_code == 422
    assert r.json()["error"] == "AsyncRequired"


def test_last_operation_initially_in_progress(client, osb_headers, provision_body):
    client.put(
        "/v2/service_instances/i3?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    r = client.get("/v2/service_instances/i3/last_operation", headers=osb_headers)
    assert r.status_code == 200
    assert r.json()["state"] == "in progress"


def test_worker_drives_provision_to_succeeded_and_writes_desired_state(
    client, osb_headers, provision_body, db, queue
):
    r = client.put(
        "/v2/service_instances/i4?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    op_id = r.json()["operation"]

    # Drain the queue and invoke the handler directly (deterministic, no sleep).
    msg = queue.dequeue(timeout=1)
    assert msg is not None
    assert msg["operation_id"] == op_id
    handle(db=db, message=msg, simulate_latency_ms=0)

    poll = client.get(
        f"/v2/service_instances/i4/last_operation?operation={op_id}",
        headers=osb_headers,
    )
    assert poll.status_code == 200
    assert poll.json()["state"] == "succeeded"

    desired = db.get_desired_state("i4")
    assert desired is not None
    assert desired["revision"] >= 1
    assert desired["domains"] == ["app.example.test"]
    assert any(c["name"] == "app-cluster" for c in desired["clusters"])


def test_repeat_identical_provision_is_idempotent_200(client, osb_headers, provision_body):
    client.put(
        "/v2/service_instances/i5?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    r2 = client.put(
        "/v2/service_instances/i5?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    assert r2.status_code == 200


def test_conflicting_provision_returns_409(client, osb_headers, provision_body):
    client.put(
        "/v2/service_instances/i6?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    diff = json.loads(json.dumps(provision_body))
    diff["parameters"]["domains"] = ["different.example.test"]
    r = client.put(
        "/v2/service_instances/i6?accepts_incomplete=true",
        headers=osb_headers, json=diff,
    )
    assert r.status_code == 409
