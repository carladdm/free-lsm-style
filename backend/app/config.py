from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from typing import Annotated


LOCALSTACK_PUBLIC_ENDPOINT = "http://localhost:4566"


class Settings(BaseSettings):
    """Configuración de variables de entorno."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    aws_region: str
    aws_endpoint_url: str | None = None  # solo en local (LocalStack)
    s3_public_endpoint: str | None = None  # solo en local: host que ve el navegador

    users_table: str
    scores_table: str
    avatars_bucket: str
    avatars_cdn_url: str | None = None  # CloudFront delante del bucket (ej. https://dxxxx.cloudfront.net)

    jwt_secret: str
    jwt_expires_minutes: int = 720

    cors_origins: Annotated[list[str], NoDecode] = []

    @field_validator("aws_endpoint_url", "s3_public_endpoint", "avatars_cdn_url", mode="before")
    @classmethod
    def _empty_to_none(cls, v):
        return v or None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v


    @model_validator(mode="after")
    def _local_public_endpoint(self):
        # En local (LocalStack) sin S3_PUBLIC_ENDPOINT: el host que ve el navegador por defecto.
        if self.aws_endpoint_url and not self.s3_public_endpoint:
            self.s3_public_endpoint = LOCALSTACK_PUBLIC_ENDPOINT
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
