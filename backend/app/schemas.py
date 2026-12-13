"""Modelos Pydantic de request/response. Nombres de campos exactos del contrato."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints

# bcrypt solo usa los primeros 72 bytes de la contraseña.
Password = Annotated[str, Field(min_length=8, max_length=72)]


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


def _normalize_email(v: str) -> str:
    return v.strip().lower()


Email = Annotated[EmailStr, AfterValidator(_normalize_email)]


class RegisterRequest(BaseModel):
    name: Name
    email: Email
    password: Password


class RegisterResponse(BaseModel):
    user_id: str


class LoginRequest(BaseModel):
    email: Email
    # Sin reglas de largo: una contraseña incorrecta debe dar 401, no 400.
    password: Annotated[str, Field(min_length=1)]


class UserOut(BaseModel):
    user_id: str
    name: str
    avatar_url: str


class LoginResponse(BaseModel):
    token: str
    user: UserOut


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


class LeaderboardEntry(BaseModel):
    name: str
    avatar_url: str
    best_score: int


class DictionaryEntry(BaseModel):
    id: str
    nivel: int
    tipo: str
    pista: str


class AvatarPresignRequest(BaseModel):
    content_type: Literal["image/png", "image/jpeg", "image/webp"]


class AvatarPresignResponse(BaseModel):
    upload_url: str
    avatar_url: str
