"""Acceso a la tabla Users (PK email)."""

import uuid
from datetime import datetime, timezone

from botocore.exceptions import ClientError

from app.aws import users_table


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
