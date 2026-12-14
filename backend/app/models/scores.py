from typing import Annotated

from pydantic import BaseModel, Field

# Límites de POST /scores (inclusive). Cambiar acá si cambia el juego.
LEVEL_MIN, LEVEL_MAX = 1, 2
SCORE_MIN, SCORE_MAX = 0, 100_000
MAX_STREAK_MIN, MAX_STREAK_MAX = 0, 1_000
DURATION_S_MIN, DURATION_S_MAX = 0, 3_600


class ScoreRequest(BaseModel):
    level: Annotated[int, Field(ge=LEVEL_MIN, le=LEVEL_MAX)]
    score: Annotated[int, Field(ge=SCORE_MIN, le=SCORE_MAX)]
    max_streak: Annotated[int, Field(ge=MAX_STREAK_MIN, le=MAX_STREAK_MAX)]
    duration_s: Annotated[float, Field(ge=DURATION_S_MIN, le=DURATION_S_MAX)]


class ScoreResponse(BaseModel):
    score_id: str
