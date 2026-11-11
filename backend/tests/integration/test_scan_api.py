"""Integration tests for /scan (S3): auth gate + missing image."""


def test_scan_without_token_401(client):
    assert client.post("/api/v1/scan", json={"image": "abc"}).status_code == 401


def test_scan_missing_image_400(client, auth_headers, seeded_user):
    resp = client.post("/api/v1/scan", json={}, headers=auth_headers)
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "BAD_REQUEST"
