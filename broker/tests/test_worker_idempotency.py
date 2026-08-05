from worker.handlers import handle


def test_processing_same_op_twice_does_not_bump_revision(client, osb_headers, provision_body, db, queue):
    client.put(
        "/v2/service_instances/w1?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    msg = queue.dequeue(timeout=1)
    handle(db=db, message=msg, simulate_latency_ms=0)
    rev1 = db.get_desired_state("w1")["revision"]

    # Re-process the same message — op state is now "succeeded", handler must no-op.
    handle(db=db, message=msg, simulate_latency_ms=0)
    rev2 = db.get_desired_state("w1")["revision"]
    assert rev1 == rev2 == 1


def test_missing_operation_is_skipped(db):
    handle(
        db=db,
        message={
            "operation_id": "op-does-not-exist",
            "instance_id": "i-nope",
            "kind": "provision",
            "service_id": "lb-service",
            "plan_id": "standard",
            "parameters": {},
        },
        simulate_latency_ms=0,
    )
    # No exception, no row written.
    assert db.get_desired_state("i-nope") is None
