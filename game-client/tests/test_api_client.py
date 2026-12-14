"""api_client.py contra un servidor HTTP falso que sigue docs/contrato-api.md."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from api_client import ClienteAPI, ErrorAPI, Sesion, Tarea

TOKEN = "token-de-prueba"
USUARIO = {"email": "ana@ejemplo.com", "password": "secreta123"}


class Contrato(BaseHTTPRequestHandler):
    recibidos: list = []

    def log_message(self, *args):
        pass

    def _responder(self, estado, cuerpo):
        datos = json.dumps(cuerpo).encode()
        self.send_response(estado)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        if self.path == "/health":
            return self._responder(200, {"status": "ok"})
        if self.path.startswith("/leaderboard"):
            return self._responder(200, [{"name": "Ana", "avatar_url": "", "best_score": 650}])
        self._responder(404, {"detail": "No existe"})

    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Contrato.recibidos.append((self.path, dict(self.headers), cuerpo))
        if self.path == "/auth/login":
            if "@" not in cuerpo["email"]:
                return self._responder(400, {"detail": "email: correo inválido"})
            if cuerpo == USUARIO:
                return self._responder(200, {"token": TOKEN, "user": {"user_id": "u1", "name": "Ana",
                                                                      "avatar_url": ""}})
            return self._responder(401, {"detail": "Email o contraseña incorrectos"})
        if self.path == "/scores":
            if self.headers.get("Authorization") != f"Bearer {TOKEN}":
                return self._responder(401, {"detail": "Token inválido o expirado"})
            return self._responder(201, {"score_id": "s1"})
        if self.path == "/falla":
            return self._responder(500, {"detail": "boom"})
        self._responder(404, {"detail": "No existe"})


@pytest.fixture
def servidor():
    Contrato.recibidos = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Contrato)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def api(servidor):
    return ClienteAPI(servidor, timeout=2)


def test_servidor_disponible(api):
    assert api.disponible()


def test_servidor_apagado():
    caido = ClienteAPI("http://127.0.0.1:9", timeout=0.5)
    assert not caido.disponible()
    with pytest.raises(ErrorAPI) as error:
        caido.iniciar_sesion(**USUARIO)
    assert error.value.sin_conexion


def test_login_correcto_normaliza_el_correo(api):
    sesion = api.iniciar_sesion("  ana@ejemplo.com ", USUARIO["password"])
    assert sesion.token == TOKEN and sesion.nombre == "Ana" and sesion.email == "ana@ejemplo.com"
    _, _, cuerpo = Contrato.recibidos[-1]
    assert cuerpo == {"email": "ana@ejemplo.com", "password": "secreta123"}


@pytest.mark.parametrize("email, password, estado, texto", [
    ("ana@ejemplo.com", "mala", 401, "no coinciden"),
    ("no-es-correo", "x", 400, "bien escrito"),
])
def test_login_con_error(api, email, password, estado, texto):
    with pytest.raises(ErrorAPI) as error:
        api.iniciar_sesion(email, password)
    assert error.value.estado == estado and texto in error.value.mensaje


def test_enviar_puntuacion_manda_jwt_y_campos_del_contrato(api):
    sesion = api.iniciar_sesion(**USUARIO)
    assert api.enviar_puntuacion(sesion, nivel=1, puntaje=650, racha_maxima=3, duracion_s=69.333) == "s1"
    ruta, cabeceras, cuerpo = Contrato.recibidos[-1]
    assert ruta == "/scores"
    assert cabeceras["Authorization"] == f"Bearer {TOKEN}"
    assert cuerpo == {"level": 1, "score": 650, "max_streak": 3, "duration_s": 69.33}


def test_enviar_puntuacion_ajusta_valores_a_los_limites(api):
    sesion = api.iniciar_sesion(**USUARIO)
    api.enviar_puntuacion(sesion, nivel=9, puntaje=999_999, racha_maxima=-4, duracion_s=99_999)
    _, _, cuerpo = Contrato.recibidos[-1]
    assert cuerpo == {"level": 2, "score": 100_000, "max_streak": 0, "duration_s": 3600}


def test_token_vencido(api):
    vencida = Sesion(token="otro", user_id="u1", nombre="Ana", email="ana@ejemplo.com")
    with pytest.raises(ErrorAPI) as error:
        api.enviar_puntuacion(vencida, 1, 10, 1, 5)
    assert error.value.sesion_vencida and "expiró" in error.value.mensaje


def test_error_del_servidor(api):
    with pytest.raises(ErrorAPI) as error:
        api._pedir("POST", "/falla", json={})
    assert error.value.estado == 500 and "problema" in error.value.mensaje


def test_ranking(api):
    assert api.ranking(5)[0]["best_score"] == 650


def test_tarea_corre_en_otro_hilo(api):
    tarea = Tarea(api.iniciar_sesion, **USUARIO)
    limite = time.time() + 5
    while not tarea.lista and time.time() < limite:
        time.sleep(0.01)
    assert tarea.lista and tarea.error is None and tarea.resultado.nombre == "Ana"


def test_tarea_guarda_el_error(api):
    tarea = Tarea(api.iniciar_sesion, "ana@ejemplo.com", "mala")
    limite = time.time() + 5
    while not tarea.lista and time.time() < limite:
        time.sleep(0.01)
    assert tarea.resultado is None and tarea.error.estado == 401
