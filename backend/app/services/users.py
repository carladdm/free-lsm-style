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


def set_avatar_url(email: str, avatar_url: str) -> None:
    """Actualiza avatar_url. Lanza UserNotFound si el usuario no existe."""
    try:
        users_table().update_item(
            Key={"email": email},
            UpdateExpression="SET avatar_url = :u",
            ExpressionAttributeValues={":u": avatar_url},
            ConditionExpression="attribute_exists(email)",
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise UserNotFound(email) from e
        raise
