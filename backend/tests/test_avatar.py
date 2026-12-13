from urllib.parse import urlparse

import boto3
import pytest
import requests

from app.config import get_settings
from app.security import create_token
from tests.conftest import TEST_USER

CDN = "https://dtest.cloudfront.net"


@pytest.fixture
def cdn(monkeypatch):
    monkeypatch.setenv("AVATARS_CDN_URL", CDN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _presign(client, headers, content_type="image/png"):
    return client.post("/avatar/presign", json={"content_type": content_type}, headers=headers)


def test_presign_ok(client, auth_headers, cdn):
    r = _presign(client, auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"upload_url", "avatar_url"}

    key = body["avatar_url"].removeprefix(f"{CDN}/")
    assert key.startswith("avatars/") and key.endswith(".png")
    assert key in urlparse(body["upload_url"]).path
    assert "X-Amz-Signature" in body["upload_url"]


def test_presign_guarda_avatar_en_login_y_leaderboard(client, auth_headers, cdn):
    avatar_url = _presign(client, auth_headers).json()["avatar_url"]

    login = client.post(
        "/auth/login", json={"email": TEST_USER["email"], "password": TEST_USER["password"]}
    ).json()
    assert login["user"]["avatar_url"] == avatar_url

    client.post(
        "/scores",
        json={"level": 1, "score": 10, "max_streak": 1, "duration_s": 5},
        headers=auth_headers,
    )
    assert client.get("/leaderboard").json()[0]["avatar_url"] == avatar_url


def test_presign_key_distinta_en_cada_subida(client, auth_headers, cdn):
    a = _presign(client, auth_headers).json()["avatar_url"]
    b = _presign(client, auth_headers).json()["avatar_url"]
    assert a != b


def test_presign_put_sube_el_archivo(client, auth_headers, cdn):
    body = _presign(client, auth_headers, "image/jpeg").json()
    r = requests.put(body["upload_url"], data=b"fake-jpeg", headers={"Content-Type": "image/jpeg"})
    assert r.status_code == 200

    s = get_settings()
    key = body["avatar_url"].removeprefix(f"{CDN}/")
    obj = boto3.client("s3", region_name=s.aws_region).get_object(Bucket=s.avatars_bucket, Key=key)
    assert obj["Body"].read() == b"fake-jpeg"
    assert obj["ContentType"] == "image/jpeg"


def test_presign_sin_token_401(client, cdn):
    assert _presign(client, {}).status_code == 401


@pytest.mark.parametrize("content_type", ["image/gif", "application/pdf", ""])
def test_presign_content_type_invalido_400(client, auth_headers, cdn, content_type):
    r = _presign(client, auth_headers, content_type)
    assert r.status_code == 400
    assert "content_type" in r.json()["detail"]


def test_presign_usuario_inexistente_404(client, cdn):
    token = create_token("u-borrado", "borrado@example.com", "Borrado")
    r = _presign(client, {"Authorization": f"Bearer {token}"})
    assert r.status_code == 404
