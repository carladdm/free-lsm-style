from fastapi import APIRouter, Depends, status

from app.services import scores
from app.models.scores import ScoreRequest, ScoreResponse
from app.security import CurrentUser, get_current_user

router = APIRouter(tags=["scores"])


@router.post("/scores", status_code=status.HTTP_201_CREATED, response_model=ScoreResponse)
def create_score(body: ScoreRequest, user: CurrentUser = Depends(get_current_user)) -> ScoreResponse:
    score_id = scores.create_score(
        user_id=user.user_id,
        name=user.name,
        level=body.level,
        score=body.score,
        max_streak=body.max_streak,
        duration_s=body.duration_s,
    )
    return ScoreResponse(score_id=score_id)
