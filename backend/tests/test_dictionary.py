import json

from app.routers.dictionary import DICTIONARY_PATH


def test_dictionary_ok_sin_token(client):
    r = client.get("/dictionary")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list) and data
    for e in data:
        assert set(e) == {"id", "nivel", "tipo", "pista"}
        assert isinstance(e["id"], str) and isinstance(e["nivel"], int)
        assert isinstance(e["tipo"], str) and isinstance(e["pista"], str)


def test_dictionary_devuelve_el_json(client):
    with DICTIONARY_PATH.open(encoding="utf-8") as f:
        assert client.get("/dictionary").json() == json.load(f)


def test_dictionary_ids_unicos(client):
    ids = [e["id"] for e in client.get("/dictionary").json()]
    assert len(ids) == len(set(ids))


def test_dictionary_no_toca_aws():
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).get("/dictionary").status_code == 200


def test_dictionary_metodo_no_permitido(client):
    assert client.post("/dictionary", json={}).status_code == 405
