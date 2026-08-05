import base64


def test_missing_auth_is_401(client):
    r = client.get("/v2/catalog", headers={"X-Broker-API-Version": "2.16"})
    assert r.status_code == 401
    assert r.headers.get("WWW-Authenticate") == "Basic"


def test_bad_creds_is_401(client):
    bad = base64.b64encode(b"broker:nope").decode()
    r = client.get(
        "/v2/catalog",
        headers={"X-Broker-API-Version": "2.16", "Authorization": f"Basic {bad}"},
    )
    assert r.status_code == 401


def test_healthz_does_not_require_auth(client):
    r = client.get("/healthz")
    assert r.status_code == 200
