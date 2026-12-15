import re

import pytest
from pydantic import TypeAdapter, ValidationError

from app.aws import new_avatar_key, public_object_url
from app.config import get_settings
from app.models.common import Password


@pytest.fixture
def settings_env(monkeypatch):
    """Permite cambiar variables de entorno y recargar la config en cada test."""

    def _set(**env):
        for k, v in env.items():
            monkeypatch.setenv(k, v or "")
        get_settings.cache_clear()

    yield _set
    get_settings.cache_clear()


def test_public_url_con_cdn(settings_env):
    settings_env(AVATARS_CDN_URL="https://dxxxx.cloudfront.net/", S3_PUBLIC_ENDPOINT=None)
    assert public_object_url("avatars/u1/abc.png") == "https://dxxxx.cloudfront.net/avatars/u1/abc.png"


def test_public_url_cdn_tiene_prioridad_sobre_local(settings_env):
    settings_env(
        AVATARS_CDN_URL="https://dxxxx.cloudfront.net",
        S3_PUBLIC_ENDPOINT="http://localhost:4566",
    )
    assert public_object_url("avatars/u1/abc.png").startswith("https://dxxxx.cloudfront.net/")


def test_public_url_sin_cdn_usa_endpoint_local(settings_env):
    settings_env(AVATARS_CDN_URL=None, S3_PUBLIC_ENDPOINT="http://localhost:4566")
    bucket = get_settings().avatars_bucket
    assert public_object_url("avatars/u1/abc.png") == f"http://localhost:4566/{bucket}/avatars/u1/abc.png"


def test_public_url_sin_configuracion_falla(settings_env):
    settings_env(AVATARS_CDN_URL="", S3_PUBLIC_ENDPOINT=None, AWS_ENDPOINT_URL=None)
    with pytest.raises(RuntimeError):
        public_object_url("avatars/u1/abc.png")


def test_local_sin_s3_public_endpoint_usa_localhost(settings_env):
    settings_env(
        AVATARS_CDN_URL=None, S3_PUBLIC_ENDPOINT=None, AWS_ENDPOINT_URL="http://localstack:4566"
    )
    bucket = get_settings().avatars_bucket
    assert public_object_url("avatars/u1/abc.png") == f"http://localhost:4566/{bucket}/avatars/u1/abc.png"


def test_api_no_arranca_sin_configuracion_de_avatares(settings_env):
    from app.main import create_app

    settings_env(AVATARS_CDN_URL=None, S3_PUBLIC_ENDPOINT=None, AWS_ENDPOINT_URL=None)
    with pytest.raises(RuntimeError):
        create_app()


def test_avatar_key_unica_por_subida():
    k1 = new_avatar_key("u1", "image/png")
    k2 = new_avatar_key("u1", "image/png")
    assert k1 != k2
    assert re.fullmatch(r"avatars/u1/[0-9a-f]{32}\.png", k1)
    assert new_avatar_key("u1", "image/jpeg").endswith(".jpg")


def test_avatar_key_rechaza_content_type():
    with pytest.raises(ValueError):
        new_avatar_key("u1", "application/pdf")


@pytest.mark.parametrize("pw", ["1234567", "x" * 73])
def test_password_invalida(pw):
    with pytest.raises(ValidationError):
        TypeAdapter(Password).validate_python(pw)


@pytest.mark.parametrize("pw", ["12345678", "x" * 72])
def test_password_valida(pw):
    assert TypeAdapter(Password).validate_python(pw) == pw


def test_presign_en_aws_usa_endpoint_regional(settings_env):
    from app.aws import s3_presign_client

    settings_env(AWS_ENDPOINT_URL=None, S3_PUBLIC_ENDPOINT=None)
    s = get_settings()
    url = s3_presign_client().generate_presigned_url(
        "put_object", Params={"Bucket": s.avatars_bucket, "Key": "avatars/a.png"}, ExpiresIn=60
    )
    assert url.startswith(f"https://{s.avatars_bucket}.s3.{s.aws_region}.amazonaws.com/avatars/a.png?")
