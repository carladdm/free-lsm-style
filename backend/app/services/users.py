"""Servicio DynamoDB: tabla Users (PK email)."""

import uuid
from datetime import datetime, timezone

from botocore.exceptions import ClientError

from app.aws import users_table
from app.services._scan import scan_all


class EmailAlreadyExists(Exception):
    pass


def create_user(name: str, email: str, password_hash: str) -> str:
    """Crea el usuario y devuelve su user_id. Lanza EmailAlreadyExists si el email ya existe."""
    user_id = str(uuid.uuid4())
    try:
        users_table().put_item(
            Item={
                "email": email,
                "user_id": user_id,
                "name": name,
                "password_hash": password_hash,
                "avatar_url": "",
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            ConditionExpression="attribute_not_exists(email)",
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise EmailAlreadyExists(email) from e
        raise
    return user_id


def get_by_email(email: str) -> dict | None:
    return users_table().get_item(Key={"email": email}).get("Item")


def list_all() -> list[dict]:
    """user_id, name y avatar_url de todos los usuarios (para el ranking)."""
    return scan_all(
        users_table(),
        ProjectionExpression="user_id, #n, avatar_url",
        ExpressionAttributeNames={"#n": "name"},  # "name" es palabra reservada
    )


class UserNotFound(Exception):
    pass


class PendingAvatarChanged(Exception):
    """La subida pendiente ya no es la que se quiere confirmar (hubo otro presign)."""


def _conditional_update(email: str, error: Exception, **kwargs) -> None:
    try:
        users_table().update_item(Key={"email": email}, **kwargs)
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise error from e
        raise


def set_pending_avatar_key(email: str, key: str) -> None:
    """Guarda la key de la subida en curso. Lanza UserNotFound si el usuario no existe.

    avatar_url no cambia hasta confirmar la subida (POST /avatar/confirm).
    """
    _conditional_update(
        email,
        UserNotFound(email),
        UpdateExpression="SET pending_avatar_key = :k",
        ExpressionAttributeValues={":k": key},
        ConditionExpression="attribute_exists(email)",
    )


def confirm_avatar(email: str, key: str, avatar_url: str) -> None:
    """Pasa la subida pendiente a avatar_url. Lanza PendingAvatarChanged si ya no es `key`."""
    _conditional_update(
        email,
        PendingAvatarChanged(email),
        UpdateExpression="SET avatar_url = :u REMOVE pending_avatar_key",
        ExpressionAttributeValues={":u": avatar_url, ":k": key},
        ConditionExpression="pending_avatar_key = :k",
    )


def discard_pending_avatar(email: str, key: str) -> None:
    """Borra la subida pendiente si sigue siendo `key` (si no, no hace nada)."""
    try:
        _conditional_update(
            email,
            PendingAvatarChanged(email),
            UpdateExpression="REMOVE pending_avatar_key",
            ExpressionAttributeValues={":k": key},
            ConditionExpression="pending_avatar_key = :k",
        )
    except PendingAvatarChanged:
        pass
