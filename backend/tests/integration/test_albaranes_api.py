"""Integration tests for albarán CRUD + filter semantics (S2)."""

from decimal import Decimal


def _payload(**overrides):
    base = {
        "fecha": "2026-03-15",
        "remitente": "Farmacia Hospitalaria",
        "destinatario": "Hospital General",
        "mercancia": "Medicamentos",
        "kilos": "12.5",
    }
    base.update(overrides)
    return base


def test_create_returns_201_with_server_classification(client, auth_headers, seeded_user):
    resp = client.post("/api/v1/albaranes", json=_payload(), headers=auth_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["id"]
    # remitente "Farmacia Hospitalaria" -> rule 8
    assert body["hoja"] == "Farmacia"
    assert body["codigo_tipo"] == "3.2"


def test_create_ignores_client_supplied_hoja(client, auth_headers, seeded_user):
    payload = _payload(hoja="NACIONAL", codigo_tipo="9.9")
    resp = client.post("/api/v1/albaranes", json=payload, headers=auth_headers)
    assert resp.status_code == 201
    assert resp.json()["hoja"] == "Farmacia"  # server recomputes


def test_kilos_round_trips_non_null(client, auth_headers, seeded_user):
    resp = client.post("/api/v1/albaranes", json=_payload(kilos="12.5"), headers=auth_headers)
    assert resp.status_code == 201
    kilos = resp.json()["kilos"]
    assert kilos is not None
    assert Decimal(str(kilos)) == Decimal("12.5")


def test_kilos_omitted_defaults_to_null(client, auth_headers, seeded_user):
    payload = _payload()
    payload.pop("kilos")
    resp = client.post("/api/v1/albaranes", json=payload, headers=auth_headers)
    assert resp.status_code == 201
    assert resp.json()["kilos"] is None


def test_unauthenticated_requests_rejected(client):
    assert client.post("/api/v1/albaranes", json=_payload()).status_code == 401
    assert client.get("/api/v1/albaranes").status_code == 401


def test_mes_anio_filter_applies_only_when_both_present(client, auth_headers, seeded_user):
    client.post("/api/v1/albaranes", json=_payload(fecha="2026-03-15"), headers=auth_headers)
    client.post("/api/v1/albaranes", json=_payload(fecha="2026-04-15"), headers=auth_headers)

    march = client.get("/api/v1/albaranes?mes=3&anio=2026", headers=auth_headers)
    assert march.status_code == 200
    assert len(march.json()) == 1
    assert march.json()[0]["fecha"].startswith("2026-03")

    # mes alone -> date filter silently skipped -> both records returned
    mes_only = client.get("/api/v1/albaranes?mes=3", headers=auth_headers)
    assert len(mes_only.json()) == 2


def test_update_reclassifies(client, auth_headers, seeded_user):
    created = client.post("/api/v1/albaranes", json=_payload(), headers=auth_headers).json()
    patched = client.patch(
        f"/api/v1/albaranes/{created['id']}",
        json={"destinatario": "General Valencia"},
        headers=auth_headers,
    )
    assert patched.status_code == 200
    # destinatario "General Valencia" -> rule 1 (VALENCIA), overriding Farmacia
    assert patched.json()["hoja"] == "VALENCIA"
    assert patched.json()["codigo_tipo"] == "3.7"


def test_delete_removes_record(client, auth_headers, seeded_user):
    created = client.post("/api/v1/albaranes", json=_payload(), headers=auth_headers).json()
    resp = client.delete(f"/api/v1/albaranes/{created['id']}", headers=auth_headers)
    assert resp.status_code == 204
    gone = client.get(f"/api/v1/albaranes/{created['id']}", headers=auth_headers)
    assert gone.status_code == 404
