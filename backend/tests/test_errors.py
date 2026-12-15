"""Mensajes de validación (400) en español."""

import pytest

from tests.conftest import TEST_USER


@pytest.mark.parametrize(
    "body, detail",
    [
        ({"name": "Nico", "email": "nico@example.com"}, "password: es obligatorio"),
        ({**TEST_USER, "password": "corta"}, "password: debe tener al menos 8 caracteres"),
        ({**TEST_USER, "password": "x" * 73}, "password: debe tener como máximo 72 caracteres"),
        ({**TEST_USER, "email": "no-es-email"}, "email: no es un email válido"),
        ({**TEST_USER, "name": "   "}, "name: no puede estar vacío"),
        ({**TEST_USER, "name": 123}, "name: debe ser texto"),
    ],
)
def test_register_errores_en_espanol(client, body, detail):
    r = client.post("/auth/register", json=body)
    assert r.status_code == 400
    assert r.json() == {"detail": detail}


@pytest.mark.parametrize(
    "cambio, detail",
    [
        ({"level": 3}, "level: debe ser menor o igual a 2"),
        ({"level": "uno"}, "level: debe ser un número entero"),
        ({"score": -1}, "score: debe ser mayor o igual a 0"),
        ({"duration_s": "x"}, "duration_s: debe ser un número"),
    ],
)
def test_scores_errores_en_espanol(client, auth_headers, cambio, detail):
    body = {"level": 1, "score": 10, "max_streak": 1, "duration_s": 5, **cambio}
    r = client.post("/scores", json=body, headers=auth_headers)
    assert r.status_code == 400
    assert r.json() == {"detail": detail}


def test_varios_errores_separados_por_punto_y_coma(client):
    r = client.post("/auth/register", json={"name": "Nico"})
    assert r.json() == {"detail": "email: es obligatorio; password: es obligatorio"}


def test_literal_en_espanol(client, auth_headers):
    r = client.post("/avatar/presign", json={"content_type": "image/gif"}, headers=auth_headers)
    assert r.json() == {
        "detail": "content_type: debe ser 'image/png', 'image/jpeg' o 'image/webp'"
    }


def test_query_en_espanol(client):
    r = client.get("/leaderboard", params={"limit": 0})
    assert r.json() == {"detail": "limit: debe ser mayor o igual a 1"}


def test_json_invalido(client):
    r = client.post(
        "/auth/login", content="{no-json", headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 400
    assert r.json() == {"detail": "el cuerpo no es un JSON válido"}


def test_cuerpo_que_no_es_objeto(client):
    r = client.post("/auth/login", json=["a"])
    assert r.status_code == 400
    assert r.json() == {"detail": "el cuerpo debe ser un objeto JSON"}


def test_sin_cuerpo(client):
    r = client.post("/auth/login")
    assert r.status_code == 400
    assert r.json() == {"detail": "falta el cuerpo de la solicitud"}
