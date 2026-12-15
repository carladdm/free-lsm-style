"""Clientes boto3. Usan AWS_ENDPOINT_URL solo si está seteada (LocalStack)."""

import uuid

import boto3
from botocore.config import Config

from app.config import get_settings


def dynamodb_resource():
    s = get_settings()
    return boto3.resource("dynamodb", region_name=s.aws_region, endpoint_url=s.aws_endpoint_url)


def users_table():
    return dynamodb_resource().Table(get_settings().users_table)


def scores_table():
    return dynamodb_resource().Table(get_settings().scores_table)


def s3_client():
    s = get_settings()
    return boto3.client("s3", region_name=s.aws_region, endpoint_url=s.aws_endpoint_url)


def s3_presign_client():
    """Cliente para firmar URLs que usa el navegador.

    En local firma contra S3_PUBLIC_ENDPOINT (ej. http://localhost:4566) con path-style,
    porque el host interno de docker (localstack:4566) no es accesible desde el navegador.
    """
    s = get_settings()
    if s.s3_public_endpoint:
        return boto3.client(
            "s3",
            region_name=s.aws_region,
            endpoint_url=s.s3_public_endpoint,
            config=Config(s3={"addressing_style": "path"}, signature_version="s3v4"),
        )
    # En AWS: endpoint regional. Con el global (s3.amazonaws.com), un bucket nuevo fuera de
    # us-east-1 puede responder con redirección y el navegador corta el preflight de CORS.
    return boto3.client(
        "s3",
        region_name=s.aws_region,
        endpoint_url=f"https://s3.{s.aws_region}.amazonaws.com",
        config=Config(s3={"addressing_style": "virtual"}, signature_version="s3v4"),
    )


AVATAR_EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def new_avatar_key(user_id: str, content_type: str) -> str:
    """Key única por subida, para que CloudFront nunca sirva una imagen vieja de caché.

    Lanza ValueError si el content_type no está permitido.
    """
    ext = AVATAR_EXTENSIONS.get(content_type)
    if ext is None:
        raise ValueError(f"content_type no permitido: {content_type}")
    return f"avatars/{user_id}/{uuid.uuid4().hex}.{ext}"


def avatars_base_url() -> str:
    """Base de las URLs públicas de avatares.

    - AWS: AVATARS_CDN_URL (CloudFront delante del bucket).
    - Local: {S3_PUBLIC_ENDPOINT}/{bucket} (LocalStack, path-style). Si falta S3_PUBLIC_ENDPOINT
      y hay AWS_ENDPOINT_URL, config usa http://localhost:4566.
    Lanza RuntimeError si no hay ninguna: la API lo verifica al arrancar.
    """
    s = get_settings()
    if s.avatars_cdn_url:
        return s.avatars_cdn_url.rstrip("/")
    if s.s3_public_endpoint:
        return f"{s.s3_public_endpoint.rstrip('/')}/{s.avatars_bucket}"
    raise RuntimeError("Configurar AVATARS_CDN_URL (AWS) o AWS_ENDPOINT_URL/S3_PUBLIC_ENDPOINT (local)")


def public_object_url(key: str) -> str:
    """URL pública de un avatar: {avatars_base_url()}/{key}."""
    return f"{avatars_base_url()}/{key}"
