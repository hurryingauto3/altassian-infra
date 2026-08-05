def test_catalog_returns_one_service_with_plan(client, osb_headers):
    r = client.get("/v2/catalog", headers=osb_headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["services"]) == 1
    svc = body["services"][0]
    assert svc["id"] == "lb-service"
    assert any(p["id"] == "standard" for p in svc["plans"])


def test_catalog_without_version_header_is_412(client, auth_header):
    r = client.get("/v2/catalog", headers=auth_header)
    assert r.status_code == 412
