import pytest


@pytest.mark.parametrize("header", [None, "", "garbage", "1.0", "3.0"])
def test_incompatible_version_header_412(client, auth_header, header):
    headers = dict(auth_header)
    if header is not None:
        headers["X-Broker-API-Version"] = header
    r = client.get("/v2/catalog", headers=headers)
    assert r.status_code == 412


@pytest.mark.parametrize("header", ["2.13", "2.14", "2.15", "2.16"])
def test_compatible_minor_versions_pass(client, auth_header, header):
    headers = {**auth_header, "X-Broker-API-Version": header}
    r = client.get("/v2/catalog", headers=headers)
    assert r.status_code == 200
