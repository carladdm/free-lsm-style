import boto3
import pytest

from app.config import get_settings


def _player(client, name: str) -> dict:
    """Registra y loguea un jugador; devuelve headers con su JWT."""
    email = f"{name.lower()}@example.com"
    client.post("/auth/register", json={"name": name, "email": email, "password": "secreta123"})
    token = client.post("/auth/login", json={"email": email, "password": "secreta123"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _play(client, headers, score: int):
    r = client.post(
        "/scores",
        json={"level": 1, "score": score, "max_streak": 1, "duration_s": 10},
        headers=headers,
    )
    assert r.status_code == 201


def test_leaderboard_vacio(client):
    r = client.get("/leaderboard")
    assert r.status_code == 200
    assert r.json() == []


def test_leaderboard_mejor_puntaje_por_usuario_y_orden(client):
    ana, beto, caro = _player(client, "Ana"), _player(client, "Beto"), _player(client, "Caro")
    for s in (50, 300, 120):
        _play(client, ana, s)
    _play(client, beto, 200)
    _play(client, caro, 500)
    _play(client, caro, 10)

    r = client.get("/leaderboard")
    assert r.status_code == 200
    assert r.json() == [
        {"name": "Caro", "avatar_url": "", "best_score": 500},
        {"name": "Ana", "avatar_url": "", "best_score": 300},
        {"name": "Beto", "avatar_url": "", "best_score": 200},
    ]


def test_leaderboard_respeta_limit(client):
    for i, name in enumerate(["Ana", "Beto", "Caro", "Dani"]):
        _play(client, _player(client, name), (i + 1) * 100)

    r = client.get("/leaderboard", params={"limit": 2})
    assert r.status_code == 200
    assert [e["name"] for e in r.json()] == ["Dani", "Caro"]


def test_leaderboard_default_10(client):
    for i in range(12):
        _play(client, _player(client, f"P{i:02d}"), i)
    assert len(client.get("/leaderboard").json()) == 10


def test_leaderboard_usa_avatar_de_users(client):
    _play(client, _player(client, "Ana"), 100)
    s = get_settings()
    boto3.resource("dynamodb", region_name=s.aws_region).Table(s.users_table).update_item(
        Key={"email": "ana@example.com"},
        UpdateExpression="SET avatar_url = :u",
        ExpressionAttributeValues={":u": "https://cdn.example.com/avatars/x/1.png"},
    )
    [entry] = client.get("/leaderboard").json()
    assert entry["avatar_url"] == "https://cdn.example.com/avatars/x/1.png"


def test_leaderboard_no_requiere_token(client):
    assert client.get("/leaderboard", headers={}).status_code == 200


@pytest.mark.parametrize("limit", [0, -1, 101, "diez"])
def test_leaderboard_limit_invalido_400(client, limit):
    r = client.get("/leaderboard", params={"limit": limit})
    assert r.status_code == 400
    assert "limit" in r.json()["detail"]
