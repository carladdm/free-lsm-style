"""
Bars & Sings: juego de ritmo para practicar Lengua de Señas Mexicana con la cámara.

    python main.py

Loop principal del juego. Nivel 1: vocales. Nivel 2: sílabas (consonante + vocal).
- ui/              pantallas, dibujo y audio
- lsm_adapter.py   niveles, estabilización y cámara + MediaPipe (usa reglas_lsm.py)
- api_client.py    conexión con el backend
"""
from __future__ import annotations

import argparse
import os
import sys

import pygame

from api_client import ClienteAPI, Sesion, Tarea
from lsm_adapter import MotorLSM
from ui import grafico as g
from ui.audio import Audio

FPS = 60
CARPETA = os.path.dirname(os.path.abspath(__file__))


def cargar_env(ruta: str = os.path.join(CARPETA, ".env")):
    """Lee game-client/.env (copia de .env.example) sin pisar variables ya definidas."""
    if not os.path.exists(ruta):
        return
    with open(ruta, encoding="utf-8") as archivo:
        for linea in archivo:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


class Arte:
    """Imágenes compartidas por las pantallas (se cargan una vez)."""

    def __init__(self):
        self.fondo = g.FondoConGolpe(g.imagen("arte", "fondo_calle.png"))
        self.logo = g.imagen("arte", "logo.png")
        # posiciones y escalas medidas sobre los diseños del menú y del juego
        self.personajes_menu = [g.Personaje("Chico.png", 0.6425, (151, 145)),
                                g.Personaje("Chica.png", 0.5975, (942, 189))]
        self.personajes_juego = [g.Personaje("Chica.png", 0.5950, (117, 190), espejo=True),
                                 g.Personaje("Chico.png", 0.6400, (945, 148), espejo=True)]


class App:
    def __init__(self):
        cargar_env()
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        if pygame.mixer.get_init() is None:
            try:
                pygame.mixer.init()
            except pygame.error:
                print("[aviso] no hay audio; el juego sigue sin sonido")
        pygame.display.set_caption("Bars & Sings")
        pygame.display.set_icon(g.microfono(2, False))
        banderas = pygame.SCALED | pygame.RESIZABLE
        try:
            self.pantalla = pygame.display.set_mode((g.ANCHO, g.ALTO), banderas, vsync=1)
        except pygame.error:
            self.pantalla = pygame.display.set_mode((g.ANCHO, g.ALTO), banderas)
        self._cargando("Cargando…")
        self.reloj = pygame.time.Clock()
        self.motor = MotorLSM(proporcion=436 / 278)
        self.motor.start()
        self.audio = Audio()
        self.arte = Arte()
        self.indice_camara: int | None = None
        # backend: el JWT solo vive en memoria mientras el juego está abierto
        self.api = ClienteAPI()
        self.sesion: Sesion | None = None
        self.sin_cuenta = False
        self.ultimo_email = ""
        self._servidor: bool | None = None
        self._revision: Tarea | None = None
        self.revisar_servidor()
        self.corriendo = True
        self._mano = False
        self._siguiente = None
        self._fundido = 0.0          # 0 = nada, 1 = negro
        self._fundiendo = 0          # 1 oscureciendo, -1 aclarando
        from ui.menu import EscenaMenu
        self.escena = EscenaMenu(self)
        self.escena.entrar()

    def _cargando(self, texto: str):
        self.pantalla.fill(g.MARINO)
        g.dibujar(self.pantalla, g.rotulo(texto, 48, relleno=g.GRAFITI, grosor=4), (g.ANCHO // 2, g.ALTO // 2))
        pygame.display.flip()

    # ---- servidor -------------------------------------------------------------
    def revisar_servidor(self):
        """Pregunta en segundo plano si el backend está operativo (GET /health)."""
        if self._revision is None:
            self._servidor = None
            self._revision = Tarea(self.api.disponible)

    @property
    def servidor_en_linea(self) -> bool | None:
        if self._revision is not None and self._revision.lista:
            self._servidor = bool(self._revision.resultado)
            self._revision = None
        return self._servidor

    @servidor_en_linea.setter
    def servidor_en_linea(self, valor: bool | None):
        self._servidor = valor

    # ---- navegación ----------------------------------------------------------
    def ir(self, escena):
        """Cambia de pantalla con un fundido corto."""
        self._siguiente = escena
        self._fundiendo = 1

    def salir(self):
        self.corriendo = False

    def cursor(self, mano: bool):
        if mano != self._mano:
            self._mano = mano
            try:
                pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if mano else pygame.SYSTEM_CURSOR_ARROW)
            except pygame.error:
                pass                      # sin cursor de mano no pasa nada

    # ---- bucle ---------------------------------------------------------------
    def ejecutar(self):
        while self.corriendo:
            dt = min(self.reloj.tick(FPS) / 1000, 0.05)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.corriendo = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                elif self._fundiendo == 0:
                    self.escena.evento(e)
            self._avanzar_fundido(dt)
            self.escena.actualizar(dt)
            self.escena.dibujar(self.pantalla)
            if self._fundido > 0:
                g.velo(self.pantalla, int(255 * self._fundido), (6, 4, 14))
            pygame.display.flip()
        self.escena.salir()
        self.motor.detener()
        self.motor.join(timeout=2)
        pygame.quit()

    def _avanzar_fundido(self, dt: float):
        if self._fundiendo == 1:
            self._fundido = min(1.0, self._fundido + dt / 0.16)
            if self._fundido >= 1.0:
                self.escena.salir()
                self.escena = self._siguiente
                self._siguiente = None
                self.cursor(False)
                self.escena.entrar()
                self._fundiendo = -1
        elif self._fundiendo == -1:
            self._fundido = max(0.0, self._fundido - dt / 0.22)
            if self._fundido <= 0.0:
                self._fundiendo = 0


def main():
    argparse.ArgumentParser(description="Bars & Sings: juego de ritmo de Lengua de Señas Mexicana").parse_args()
    App().ejecutar()


if __name__ == "__main__":
    sys.exit(main())
