from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.aws import avatars_base_url
from app.config import get_settings
from app.errors import validation_message
from app.routers import auth, avatar, dictionary, health, leaderboard, lsm, scores


def create_app() -> FastAPI:
    settings = get_settings()
    avatars_base_url()  # falla al arrancar si falta la configuración de avatares
    app = FastAPI(title="IAM-Ready API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # El contrato usa 400 para datos inválidos (FastAPI por defecto da 422).
    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_: Request, exc: RequestValidationError):
        return JSONResponse(status_code=400, content={"detail": validation_message(exc)})

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(scores.router)
    app.include_router(leaderboard.router)
    app.include_router(dictionary.router)
    app.include_router(avatar.router)
    app.include_router(lsm.router)
    return app


app = create_app()
