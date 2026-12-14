from decimal import Decimal

import boto3
import pytest

from app.config import get_settings
from app.models.scores import (
    DURATION_S_MAX,
    DURATION_S_MIN,
    LEVEL_MAX,
    LEVEL_MIN,
    MAX_STREAK_MAX,
    MAX_STREAK_MIN,
    SCORE_MAX,
    SCORE_MIN,
)
from app.security import create_token

SCORE = {"level": 1, "score": 120, "max_streak": 5, "duration_s": 42.5}


def _scores_items() -> list[dict]:
    s = get_settings()
    return boto3.resource("dynamodb", region_name=s.aws_region).Table(s.scores_table).scan()["Items"]


def test_score_ok(client, auth_headers):
    r = client.post("/scores", json=SCORE, headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"score_id"}

    [item] = _scores_items()
    assert item["score_id"] == body["score_id"]
    assert item["name"] == "Nico"
    assert item["user_id"]
    assert item["created_at"]
    assert (item["level"], item["score"], item["max_streak"]) == (1, 120, 5)
    assert item["duration_s"] == Decimal("42.5")


def test_varios_scores_no_se_pisan(client, auth_headers):
    ids = {client.post("/scores", json=SCORE, headers=auth_headers).json()["score_id"] for _ in range(5)}
    assert len(ids) == 5
    assert len(_scores_items()) == 5


def test_score_sin_token_401(client):
    r = client.post("/scores", json=SCORE)
    assert r.status_code == 401
    assert _scores_items() == []


def test_score_token_invalido_401(client):
    r = client.post("/scores", json=SCORE, headers={"Authorization": "Bearer no.es.jwt"})
    assert r.status_code == 401


def test_score_token_expirado_401(client, monkeypatch):
    monkeypatch.setenv("JWT_EXPIRES_MINUTES", "-1")
    get_settings.cache_clear()
    expired = create_token("u1", "a@b.com", "Ana")
    monkeypatch.setenv("JWT_EXPIRES_MINUTES", "60")
    get_settings.cache_clear()
    r = client.post("/scores", json=SCORE, headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


@pytest.mark.parametrize(
    "cambio",
    [
        {"level": LEVEL_MIN - 1},
        {"level": LEVEL_MAX + 1},
        {"score": SCORE_MIN - 1},
        {"score": SCORE_MAX + 1},
        {"max_streak": MAX_STREAK_MIN - 1},
        {"max_streak": MAX_STREAK_MAX + 1},
        {"duration_s": DURATION_S_MIN - 0.1},
        {"duration_s": DURATION_S_MAX + 0.1},
        {"score": "mucho"},
    ],
)
def test_score_fuera_de_rango_400(client, auth_headers, cambio):
    r = client.post("/scores", json={**SCORE, **cambio}, headers=auth_headers)
    assert r.status_code == 400
    [campo] = cambio
    assert campo in r.json()["detail"]
    assert _scores_items() == []


@pytest.mark.parametrize(
    "limites",
    [
        {"level": LEVEL_MIN, "score": SCORE_MIN, "max_streak": MAX_STREAK_MIN, "duration_s": DURATION_S_MIN},
        {"level": LEVEL_MAX, "score": SCORE_MAX, "max_streak": MAX_STREAK_MAX, "duration_s": DURATION_S_MAX},
    ],
)
def test_score_en_los_limites_201(client, auth_headers, limites):
    r = client.post("/scores", json=limites, headers=auth_headers)
    assert r.status_code == 201


@pytest.mark.parametrize("falta", list(SCORE))
def test_score_campo_faltante_400(client, auth_headers, falta):
    body = {k: v for k, v in SCORE.items() if k != falta}
    r = client.post("/scores", json=body, headers=auth_headers)
    assert r.status_code == 400
