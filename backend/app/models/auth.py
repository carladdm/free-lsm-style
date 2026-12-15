from typing import Annotated

from pydantic import BaseModel, Field

from app.models.common import Email, Name, Password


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
