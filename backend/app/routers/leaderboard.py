from fastapi import APIRouter, Query

from app.services import scores, users
from app.models.leaderboard import LeaderboardEntry

router = APIRouter(tags=["leaderboard"])


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
def leaderboard(limit: int = Query(10, ge=1, le=100)) -> list[LeaderboardEntry]:
    # Mejor puntaje por usuario (MVP: scan de Scores y orden en la API).
    best: dict[str, dict] = {}
    for item in scores.list_all():
        uid = item["user_id"]
        if uid not in best or item["score"] > best[uid]["score"]:
            best[uid] = item

    if not best:
        return []

    # Nombre y avatar actuales desde Users; si el usuario no está, se usa el name del score.
    profiles = {u["user_id"]: u for u in users.list_all()}

    ranking = sorted(best.values(), key=lambda i: (-i["score"], i.get("name", "")))
    out = []
    for item in ranking[:limit]:
        profile = profiles.get(item["user_id"], {})
        out.append(
            LeaderboardEntry(
                name=profile.get("name") or item.get("name", ""),
                avatar_url=profile.get("avatar_url") or "",
                best_score=int(item["score"]),
            )
        )
    return out
