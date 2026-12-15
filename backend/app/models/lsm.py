from typing import Annotated

from pydantic import BaseModel, Field

# MediaPipe da 21 puntos por mano.
Punto3D = Annotated[list[float], Field(min_length=3, max_length=3)]
Punto2D = Annotated[list[float], Field(min_length=2, max_length=2)]


class LsmPredictRequest(BaseModel):
    # hand_world_landmarks: [x, y, z] en metros.
    mundo: list[Punto3D] = Field(min_length=21, max_length=21)
    # hand_landmarks en píxeles: [x * ancho, y * alto] de la imagen ya espejada.
    puntos: list[Punto2D] = Field(min_length=21, max_length=21)


class LsmPredictResponse(BaseModel):
    letra: str | None  # None si la confianza es menor a 0.6
    confianza: float
