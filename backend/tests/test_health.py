from fastapi.testclient import TestClient


def test_health_ok_sin_aws():
    # Sin fixture aws: /health no debe tocar AWS.
    from app.main import app

    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_cors_permite_origen_configurado(client):
    r = client.options(
        "/health",
        headers={"Origin": "http://localhost:5500", "Access-Control-Request-Method": "GET"},
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5500"


def test_security_token_roundtrip(aws):
    from app.security import create_token, decode_token, hash_password, verify_password

    h = hash_password("abc12345")
    assert verify_password("abc12345", h)
    assert not verify_password("otra", h)

    user = decode_token(create_token("u1", "a@b.com", "Ana"))
    assert (user.user_id, user.email, user.name) == ("u1", "a@b.com", "Ana")
