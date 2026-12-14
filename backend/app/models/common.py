"""Tipos de campo compartidos."""

from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints

# bcrypt solo usa los primeros 72 bytes de la contraseña.
Password = Annotated[str, Field(min_length=8, max_length=72)]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


def _normalize_email(v: str) -> str:
    return v.strip().lower()


Email = Annotated[EmailStr, AfterValidator(_normalize_email)]
