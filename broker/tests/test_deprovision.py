from worker.handlers import handle


def test_deprovision_flow(client, osb_headers, provision_body, db, queue):
    client.put(
        "/v2/service_instances/d1?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    handle(db=db, message=queue.dequeue(timeout=1), simulate_latency_ms=0)
    assert db.get_desired_state("d1") is not None

    r = client.delete(
        "/v2/service_instances/d1"
        "?service_id=lb-service&plan_id=standard&accepts_incomplete=true",
        headers=osb_headers,
    )
    assert r.status_code == 202
    op_id = r.json()["operation"]

    handle(db=db, message=queue.dequeue(timeout=1), simulate_latency_ms=0)

    poll = client.get(
        f"/v2/service_instances/d1/last_operation?operation={op_id}",
        headers=osb_headers,
    )
    # OSB v2.16 says successful deprovision last_operation should be 410 GONE.
    assert poll.status_code == 410

    inst = db.get_instance("d1")
    assert inst is not None and inst["state"] == "deleted"
    assert db.get_desired_state("d1") is None


def test_deprovision_without_accepts_incomplete_is_422(client, osb_headers, provision_body):
    client.put(
        "/v2/service_instances/d2?accepts_incomplete=true",
        headers=osb_headers, json=provision_body,
    )
    r = client.delete(
        "/v2/service_instances/d2?service_id=lb-service&plan_id=standard",
        headers=osb_headers,
    )
    assert r.status_code == 422
    assert r.json()["error"] == "AsyncRequired"


def test_deprovision_unknown_instance_is_410(client, osb_headers):
    r = client.delete(
        "/v2/service_instances/never-existed"
        "?service_id=lb-service&plan_id=standard&accepts_incomplete=true",
        headers=osb_headers,
    )
    assert r.status_code == 410
