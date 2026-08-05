import copy


def test_missing_domains_is_400_and_no_task_enqueued(client, osb_headers, provision_body, queue):
    bad = copy.deepcopy(provision_body)
    del bad["parameters"]["domains"]
    r = client.put(
        "/v2/service_instances/v1?accepts_incomplete=true",
        headers=osb_headers, json=bad,
    )
    assert r.status_code == 400
    # Confirm nothing was enqueued.
    assert queue.dequeue(timeout=1) is None


def test_unknown_parameter_field_is_400(client, osb_headers, provision_body):
    bad = copy.deepcopy(provision_body)
    bad["parameters"]["typo_field"] = 1
    r = client.put(
        "/v2/service_instances/v2?accepts_incomplete=true",
        headers=osb_headers, json=bad,
    )
    assert r.status_code == 400


def test_bad_port_is_400(client, osb_headers, provision_body):
    bad = copy.deepcopy(provision_body)
    bad["parameters"]["upstream"]["port"] = 99999
    r = client.put(
        "/v2/service_instances/v3?accepts_incomplete=true",
        headers=osb_headers, json=bad,
    )
    assert r.status_code == 400


def test_malformed_json_is_400(client, osb_headers):
    r = client.put(
        "/v2/service_instances/v4?accepts_incomplete=true",
        headers={**osb_headers, "Content-Type": "application/json"},
        content="not json",
    )
    assert r.status_code == 400
