"""
Conexión HTTP con el backend, según docs/contrato-api.md (rama feat/backend-aws):

- GET  /health            ¿el servidor está operativo?
- POST /auth/login        el juego inicia sesión y recibe un JWT
- POST /scores            con el JWT: {level, score, max_streak, duration_s}
- GET  /leaderboard       ranking

Configuración: API_BASE_URL y API_TIMEOUT_SEG (variables de entorno o game-client/.env).

Cada llamada tiene tiempo límite. Si el servidor no responde se lanza ErrorAPI con un mensaje
listo para mostrar y el juego sigue funcionando sin conexión. Las pantallas usan `Tarea` para
llamar al servidor en un hilo y que la ventana no se congele.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass

import requests

URL_POR_DEFECTO = "http://localhost:8000"

# Límites de POST /scores en el backend (backend/app/models/scores.py)
NIVEL_MIN, NIVEL_MAX = 1, 2
PUNTAJE_MAX = 100_000
RACHA_MAX = 1_000
DURACION_MAX_S = 3_600


class ErrorAPI(Exception):
    def __init__(self, mensaje: str, estado: int | None = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.estado = estado

    @property
    def sin_conexion(self) -> bool:
        return self.estado is None

    @property
    def sesion_vencida(self) -> bool:
        return self.estado == 401


@dataclass(frozen=True)
class Sesion:
    token: str
    user_id: str
    nombre: str
    email: str
    avatar_url: str = ""


def url_base() -> str:
    """Backend (variable API_BASE_URL): local con docker compose o la URL de ECS Fargate."""
    return (os.environ.get("API_BASE_URL") or URL_POR_DEFECTO).rstrip("/")


def tiempo_limite() -> float:
    """Segundos máximos de espera por llamada (variable API_TIMEOUT_SEG)."""
    try:
        valor = float(os.environ.get("API_TIMEOUT_SEG", 5))
    except ValueError:
        valor = 5.0
    return min(max(valor, 0.5), 30.0)


class ClienteAPI:
    def __init__(self, base_url: str | None = None, timeout: float | None = None):
        self.base_url = (base_url or url_base()).rstrip("/")
        self.timeout = timeout or tiempo_limite()
        self._http = requests.Session()

    def disponible(self) -> bool:
        try:
            r = self._http.get(f"{self.base_url}/health", timeout=self.timeout)
            return r.status_code == 200 and r.json().get("status") == "ok"
        except (requests.RequestException, ValueError):
            return False

    def iniciar_sesion(self, email: str, password: str) -> Sesion:
        email = email.strip()
        try:
            datos = self._pedir("POST", "/auth/login", json={"email": email, "password": password})
        except ErrorAPI as error:
            if error.estado == 401:
                raise ErrorAPI("Ese correo y contraseña no coinciden. Revísalos o crea tu cuenta en la web.", 401)
            if error.estado == 400:
                raise ErrorAPI("Revisa que el correo esté bien escrito.", 400)
            raise
        usuario = datos.get("user") or {}
        if not datos.get("token"):
            raise ErrorAPI("El servidor no mandó la sesión. Intenta de nuevo.", 200)
        return Sesion(token=datos["token"], user_id=usuario.get("user_id", ""),
                      nombre=usuario.get("name") or email, email=email.lower(),
                      avatar_url=usuario.get("avatar_url") or "")

    def enviar_puntuacion(self, sesion: Sesion, nivel: int, puntaje: int, racha_maxima: int,
                          duracion_s: float) -> str:
        """Guarda la puntuación de un nivel. Regresa el score_id."""
        cuerpo = {
            "level": int(min(max(nivel, NIVEL_MIN), NIVEL_MAX)),
            "score": int(min(max(puntaje, 0), PUNTAJE_MAX)),
            "max_streak": int(min(max(racha_maxima, 0), RACHA_MAX)),
            "duration_s": round(float(min(max(duracion_s, 0.0), DURACION_MAX_S)), 2),
        }
        try:
            datos = self._pedir("POST", "/scores", json=cuerpo, token=sesion.token)
        except ErrorAPI as error:
            if error.estado == 401:
                raise ErrorAPI("Tu sesión expiró. Vuelve a iniciar sesión para guardar tus puntos.", 401)
            raise
        return str(datos.get("score_id", ""))

    def ranking(self, limite: int = 10) -> list[dict]:
        return self._pedir("GET", "/leaderboard", params={"limit": limite})

    def _pedir(self, metodo: str, ruta: str, *, json=None, params=None, token: str | None = None):
        cabeceras = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            r = self._http.request(metodo, f"{self.base_url}{ruta}", json=json, params=params,
                                   headers=cabeceras, timeout=self.timeout)
        except requests.Timeout:
            raise ErrorAPI("El servidor tardó demasiado en responder.")
        except requests.RequestException:
            raise ErrorAPI("No hay conexión con el servidor.")
        if r.status_code >= 500:
            raise ErrorAPI("El servidor tuvo un problema. Intenta más tarde.", r.status_code)
        if r.status_code >= 400:
            raise ErrorAPI(_detalle(r) or "El servidor rechazó la petición.", r.status_code)
        try:
            return r.json()
        except ValueError:
            raise ErrorAPI("El servidor respondió algo inesperado.", r.status_code)


def _detalle(respuesta: requests.Response) -> str | None:
    try:
        detalle = respuesta.json().get("detail")
    except (ValueError, AttributeError):
        return None
    return detalle if isinstance(detalle, str) else None


class Tarea:
    """Corre una llamada al servidor en un hilo; la pantalla revisa `lista` en cada cuadro."""

    def __init__(self, funcion, *args, **kwargs):
        self.lista = False
        self.resultado = None
        self.error: ErrorAPI | None = None
        threading.Thread(target=self._correr, args=(funcion, args, kwargs), daemon=True).start()

    def _correr(self, funcion, args, kwargs):
        try:
            self.resultado = funcion(*args, **kwargs)
        except ErrorAPI as error:
            self.error = error
        except Exception as error:  # noqa: BLE001 - que un fallo raro no tumbe el juego
            self.error = ErrorAPI(f"Error inesperado: {error}")
        finally:
            self.lista = True
