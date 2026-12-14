from typing import Literal

from pydantic import BaseModel


class AvatarPresignRequest(BaseModel):
    content_type: Literal["image/png", "image/jpeg", "image/webp"]


class AvatarPresignResponse(BaseModel):
    upload_url: str
    avatar_url: str


class AvatarConfirmResponse(BaseModel):
    avatar_url: str
