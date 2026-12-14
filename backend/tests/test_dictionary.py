import json

from app.routers.dictionary import DICTIONARY_PATH

VOCALES = ["A", "E", "I", "O", "U"]
SILABAS = ["MA", "PA", "LA", "SA", "TA"]


def test_dictionary_ok_sin_token(client):
    r = client.get("/dictionary")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list) and data
    for e in data:
        assert set(e) == {"id", "nivel", "tipo", "pista"}
        assert isinstance(e["id"], str) and isinstance(e["nivel"], int)
        assert isinstance(e["tipo"], str) and isinstance(e["pista"], str)


def test_dictionary_nivel_1_vocales(client):
    nivel1 = [e for e in client.get("/dictionary").json() if e["nivel"] == 1]
    assert [e["id"] for e in nivel1] == VOCALES
    for e in nivel1:
        assert e["tipo"] == "letra"
        assert e["pista"] == f"Haz la seña de la letra {e['id']}"


def test_dictionary_nivel_2_silabas(client):
    nivel2 = [e for e in client.get("/dictionary").json() if e["nivel"] == 2]
    assert [e["id"] for e in nivel2] == SILABAS
    for e in nivel2:
        assert e["tipo"] == "silaba"
        assert e["pista"] == f"Haz la seña de la sílaba {e['id']}"


def test_dictionary_solo_niveles_1_y_2(client):
    data = client.get("/dictionary").json()
    assert len(data) == 10
    assert {e["nivel"] for e in data} == {1, 2}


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
