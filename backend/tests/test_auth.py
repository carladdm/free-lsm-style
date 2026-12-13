import boto3
import pytest

from app.config import get_settings
from app.security import verify_password
from tests.conftest import TEST_USER


def _get_user(email: str) -> dict:
    s = get_settings()
    table = boto3.resource("dynamodb", region_name=s.aws_region).Table(s.users_table)
    return table.get_item(Key={"email": email}).get("Item")


# ---------- POST /auth/register ----------


def test_register_ok(client):
    r = client.post("/auth/register", json=TEST_USER)
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"user_id"}
    assert body["user_id"]

    item = _get_user(TEST_USER["email"])
    assert item["user_id"] == body["user_id"]
    assert item["name"] == TEST_USER["name"]
    assert item["avatar_url"] == ""
    assert item["created_at"]
    assert item["password_hash"] != TEST_USER["password"]
    assert verify_password(TEST_USER["password"], item["password_hash"])


def test_register_normaliza_email(client):
    r = client.post("/auth/register", json={**TEST_USER, "email": "  Nico@Example.COM "})
    assert r.status_code == 201
    assert _get_user("nico@example.com") is not None


def test_register_email_duplicado_409(client):
    assert client.post("/auth/register", json=TEST_USER).status_code == 201
    r = client.post("/auth/register", json={**TEST_USER, "email": "NICO@example.com"})
    assert r.status_code == 409
    assert isinstance(r.json()["detail"], str)


@pytest.mark.parametrize(
    "cambio",
    [
        {"password": "corta"},
        {"password": "x" * 73},
        {"email": "no-es-email"},
        {"name": "   "},
        {"name": "x" * 51},
    ],
)
def test_register_datos_invalidos_400(client, cambio):
    r = client.post("/auth/register", json={**TEST_USER, **cambio})
    assert r.status_code == 400
    assert isinstance(r.json()["detail"], str)


@pytest.mark.parametrize("falta", ["name", "email", "password"])
def test_register_campo_faltante_400(client, falta):
    body = {k: v for k, v in TEST_USER.items() if k != falta}
    r = client.post("/auth/register", json=body)
    assert r.status_code == 400
    assert falta in r.json()["detail"]
