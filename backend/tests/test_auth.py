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


# ---------- POST /auth/login ----------


def _login(client, email=TEST_USER["email"], password=TEST_USER["password"]):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_login_ok(client):
    user_id = client.post("/auth/register", json=TEST_USER).json()["user_id"]
    r = _login(client)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"token", "user"}
    assert body["user"] == {"user_id": user_id, "name": TEST_USER["name"], "avatar_url": ""}

    from app.security import decode_token

    claims = decode_token(body["token"])
    assert (claims.user_id, claims.email, claims.name) == (user_id, TEST_USER["email"], TEST_USER["name"])


def test_login_email_sin_importar_mayusculas(client):
    client.post("/auth/register", json=TEST_USER)
    assert _login(client, email="NICO@Example.com").status_code == 200


def test_login_password_incorrecta_401(client):
    client.post("/auth/register", json=TEST_USER)
    r = _login(client, password="otra-clave-123")
    assert r.status_code == 401
    assert r.json() == {"detail": "Email o contraseña incorrectos"}


def test_login_email_inexistente_401_mismo_mensaje(client):
    r = _login(client, email="nadie@example.com")
    assert r.status_code == 401
    assert r.json() == {"detail": "Email o contraseña incorrectos"}


def test_login_password_corta_da_401_no_400(client):
    client.post("/auth/register", json=TEST_USER)
    assert _login(client, password="x").status_code == 401


@pytest.mark.parametrize("body", [{}, {"email": "nico@example.com"}, {"email": "malo", "password": "x"}])
def test_login_datos_invalidos_400(client, body):
    r = client.post("/auth/login", json=body)
    assert r.status_code == 400


def test_fixture_token_funciona(token):
    assert token.count(".") == 2
