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


class ScoreRequest(BaseModel):
    level: Annotated[int, Field(ge=1)]
    score: Annotated[int, Field(ge=0)]
    max_streak: Annotated[int, Field(ge=0)]
    duration_s: Annotated[float, Field(ge=0)]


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
