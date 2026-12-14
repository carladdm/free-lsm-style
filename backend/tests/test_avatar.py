from urllib.parse import urlparse

import boto3
import pytest
import requests

from app.config import get_settings
from app.routers.avatar import MAX_AVATAR_BYTES
from app.security import create_token
from app.services import users
from tests.conftest import TEST_USER

CDN = "https://dtest.cloudfront.net"  # AVATARS_CDN_URL de conftest


def _presign(client, headers, content_type="image/png"):
    return client.post("/avatar/presign", json={"content_type": content_type}, headers=headers)


def _put(upload_url, data=b"fake-png", content_type="image/png"):
    r = requests.put(upload_url, data=data, headers={"Content-Type": content_type})
    assert r.status_code == 200
    return r


def _confirm(client, headers):
    return client.post("/avatar/confirm", headers=headers)


def _login_avatar(client):
    r = client.post(
        "/auth/login", json={"email": TEST_USER["email"], "password": TEST_USER["password"]}
    )
    return r.json()["user"]["avatar_url"]


def _key(avatar_url):
    return avatar_url.removeprefix(f"{CDN}/")


def _s3():
    return boto3.client("s3", region_name=get_settings().aws_region)


# --- presign ---


def test_presign_ok(client, auth_headers):
    r = _presign(client, auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"upload_url", "avatar_url"}

    key = _key(body["avatar_url"])
    assert key.startswith("avatars/") and key.endswith(".png")
    assert key in urlparse(body["upload_url"]).path
    assert "X-Amz-Signature" in body["upload_url"]


def test_presign_no_guarda_avatar_url(client, auth_headers):
    _presign(client, auth_headers)
    assert _login_avatar(client) == ""


def test_presign_key_distinta_en_cada_subida(client, auth_headers):
    a = _presign(client, auth_headers).json()["avatar_url"]
    b = _presign(client, auth_headers).json()["avatar_url"]
    assert a != b


def test_presign_put_sube_el_archivo(client, auth_headers):
    body = _presign(client, auth_headers, "image/jpeg").json()
    _put(body["upload_url"], b"fake-jpeg", "image/jpeg")

    obj = _s3().get_object(Bucket=get_settings().avatars_bucket, Key=_key(body["avatar_url"]))
    assert obj["Body"].read() == b"fake-jpeg"
    assert obj["ContentType"] == "image/jpeg"


def test_presign_sin_token_401(client):
    assert _presign(client, {}).status_code == 401


@pytest.mark.parametrize("content_type", ["image/gif", "application/pdf", ""])
def test_presign_content_type_invalido_400(client, auth_headers, content_type):
    r = _presign(client, auth_headers, content_type)
    assert r.status_code == 400
    assert "content_type" in r.json()["detail"]


def test_presign_usuario_inexistente_404(client):
    token = create_token("u-borrado", "borrado@example.com", "Borrado")
    assert _presign(client, {"Authorization": f"Bearer {token}"}).status_code == 404


# --- confirm ---


def test_confirm_ok_guarda_avatar_en_login_y_leaderboard(client, auth_headers):
    body = _presign(client, auth_headers).json()
    _put(body["upload_url"])

    r = _confirm(client, auth_headers)
    assert r.status_code == 200
    assert r.json() == {"avatar_url": body["avatar_url"]}
    assert _login_avatar(client) == body["avatar_url"]

    client.post(
        "/scores",
        json={"level": 1, "score": 10, "max_streak": 1, "duration_s": 5},
        headers=auth_headers,
    )
    assert client.get("/leaderboard").json()[0]["avatar_url"] == body["avatar_url"]


def test_confirm_sin_presign_400(client, auth_headers):
    r = _confirm(client, auth_headers)
    assert r.status_code == 400
    assert "pendiente" in r.json()["detail"]


def test_confirm_sin_put_400_y_conserva_avatar_anterior(client, auth_headers):
    primero = _presign(client, auth_headers).json()
    _put(primero["upload_url"])
    _confirm(client, auth_headers)

    _presign(client, auth_headers)  # subida que nunca llega a S3
    r = _confirm(client, auth_headers)
    assert r.status_code == 400
    assert r.json() == {"detail": "No se encontró la imagen subida"}
    assert _login_avatar(client) == primero["avatar_url"]


def test_confirm_dos_veces_400(client, auth_headers):
    _put(_presign(client, auth_headers).json()["upload_url"])
    assert _confirm(client, auth_headers).status_code == 200
    assert _confirm(client, auth_headers).status_code == 400


def test_confirm_usa_la_ultima_subida(client, auth_headers):
    viejo = _presign(client, auth_headers).json()
    _put(viejo["upload_url"])
    nuevo = _presign(client, auth_headers).json()
    _put(nuevo["upload_url"])

    assert _confirm(client, auth_headers).json() == {"avatar_url": nuevo["avatar_url"]}


def test_confirm_imagen_mayor_a_2mb_400_y_se_borra(client, auth_headers):
    body = _presign(client, auth_headers).json()
    _put(body["upload_url"], b"x" * (MAX_AVATAR_BYTES + 1))

    r = _confirm(client, auth_headers)
    assert r.status_code == 400
    assert r.json() == {"detail": "La imagen supera el máximo de 2 MB"}
    assert _login_avatar(client) == ""

    s3 = _s3()
    listado = s3.list_objects_v2(Bucket=get_settings().avatars_bucket, Prefix="avatars/")
    assert listado.get("KeyCount", 0) == 0
    assert "pendiente" in _confirm(client, auth_headers).json()["detail"]


def test_confirm_imagen_de_2mb_justos_ok(client, auth_headers):
    _put(_presign(client, auth_headers).json()["upload_url"], b"x" * MAX_AVATAR_BYTES)
    assert _confirm(client, auth_headers).status_code == 200


def test_confirm_sin_token_401(client):
    assert _confirm(client, {}).status_code == 401


def test_confirm_usuario_inexistente_404(client):
    token = create_token("u-borrado", "borrado@example.com", "Borrado")
    assert _confirm(client, {"Authorization": f"Bearer {token}"}).status_code == 404


def test_confirm_avatar_rechaza_key_vieja(client, auth_headers):
    """Si entre el head_object y el guardado hubo otro presign, no se pisa la subida nueva."""
    viejo = _key(_presign(client, auth_headers).json()["avatar_url"])
    _presign(client, auth_headers)
    with pytest.raises(users.PendingAvatarChanged):
        users.confirm_avatar(TEST_USER["email"], viejo, f"{CDN}/{viejo}")
