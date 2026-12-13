"""Modelos Pydantic de request/response. Nombres de campos exactos del contrato."""

from typing import Annotated

from pydantic import Field

# bcrypt solo usa los primeros 72 bytes de la contraseña.
Password = Annotated[str, Field(min_length=8, max_length=72)]
