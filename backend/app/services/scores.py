"""Servicio DynamoDB: tabla Scores (PK user_id, SK created_at)."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from botocore.exceptions import ClientError

from app.aws import scores_table
from app.services._scan import scan_all


def create_score(
    user_id: str, name: str, level: int, score: int, max_streak: int, duration_s: float
) -> str:
    """Guarda un puntaje y devuelve su score_id."""
    score_id = str(uuid.uuid4())
    item = {
        "user_id": user_id,
        "score_id": score_id,
        "name": name,
        "level": level,
        "score": score,
        "max_streak": max_streak,
        # DynamoDB no acepta float: se guarda como Decimal.
        "duration_s": Decimal(str(duration_s)),
    }
    # created_at es la SK: si dos puntajes del mismo usuario caen en el mismo
    # microsegundo, se reintenta con un timestamp nuevo en vez de pisar el anterior.
    for _ in range(3):
        item["created_at"] = datetime.now(timezone.utc).isoformat()
        try:
            scores_table().put_item(
                Item=item, ConditionExpression="attribute_not_exists(created_at)"
            )
            return score_id
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
    raise RuntimeError("No se pudo guardar el puntaje")


def list_all() -> list[dict]:
    """user_id, name y score de todos los puntajes (para el ranking)."""
    return scan_all(
        scores_table(),
        ProjectionExpression="user_id, #n, score",
        ExpressionAttributeNames={"#n": "name"},
    )
