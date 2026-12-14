from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.aws import avatars_base_url
from app.config import get_settings
from app.routers import auth, avatar, dictionary, health, leaderboard, scores


def _validation_message(exc: RequestValidationError) -> str:
    """Convierte los errores de Pydantic en un mensaje corto: 'campo: problema; ...'."""
    parts = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
        field = ".".join(loc)
        parts.append(f"{field}: {err.get('msg')}" if field else str(err.get("msg")))
    return "; ".join(parts) or "Datos inválidos"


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
        return JSONResponse(status_code=400, content={"detail": _validation_message(exc)})

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(scores.router)
    app.include_router(leaderboard.router)
    app.include_router(dictionary.router)
    app.include_router(avatar.router)
    return app


app = create_app()
