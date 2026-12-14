"""
Hilos de cámara:

- MotorLSM: carga MediaPipe + el modelo al abrir el juego y, cuando se le asigna una cámara,
  lee cuadros y reconoce la seña sin trabar la ventana.
- BuscadorCamaras: prueba los índices de cámara y muestra una vista previa de cada una,
  para que el jugador elija con cuál jugar.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from dataclasses import dataclass

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from reglas_lsm import Lectura, LectorLSM, abrir_camara, dibujar_mano  # noqa: E402

ANCHO_DETECCION = 640     # MediaPipe trabaja sobre una copia chica: más cuadros por segundo


def recortar_centro(imagen: np.ndarray, proporcion: float) -> np.ndarray:
    alto, ancho = imagen.shape[:2]
    if ancho / alto > proporcion:
        nuevo = int(alto * proporcion)
        x = (ancho - nuevo) // 2
        return np.ascontiguousarray(imagen[:, x:x + nuevo])
    nuevo = int(ancho / proporcion)
    y = (alto - nuevo) // 2
    return np.ascontiguousarray(imagen[y:y + nuevo])


@dataclass
class Cuadro:
    numero: int
    imagen: np.ndarray    # RGB, recortada a la proporción del recuadro
    lectura: Lectura


class MotorLSM(threading.Thread):
    CARGANDO, LISTO, ERROR = "cargando", "listo", "error"
    APAGADA, ABRIENDO, ACTIVA, FALLO = "apagada", "abriendo", "activa", "fallo"

    def __init__(self, proporcion: float):
        super().__init__(daemon=True, name="MotorLSM")
        self.proporcion = proporcion
        self.estado = self.CARGANDO
        self.camara = self.APAGADA
        self.error = ""
        self.modo = ""
        self.cuadros_por_segundo = 0.0
        self._pedido: int | None = None
        self._cuadro: Cuadro | None = None
        self._candado = threading.Lock()
        self._despertar = threading.Event()
        self._parar = threading.Event()

    # ---- API para el juego ---------------------------------------------------
    @property
    def cuadro(self) -> Cuadro | None:
        with self._candado:
            return self._cuadro

    def usar_camara(self, indice: int):
        with self._candado:
            self._cuadro = None
        self.camara = self.ABRIENDO
        self._pedido = indice
        self._despertar.set()

    def apagar_camara(self):
        self._pedido = None
        self._despertar.set()

    def detener(self):
        self._parar.set()
        self._despertar.set()

    # ---- hilo ----------------------------------------------------------------
    def run(self):
        try:
            lector = LectorLSM()
        except Exception as error:  # noqa: BLE001 - se muestra en pantalla
            self.error = f"No pude iniciar el detector de manos: {error}"
            self.estado = self.ERROR
            return
        self.modo = lector.modo
        self.estado = self.LISTO

        cap, indice, fallos, numero = None, None, 0, 0
        marca, cuenta = time.perf_counter(), 0
        try:
            while not self._parar.is_set():
                if self._pedido != indice:
                    if cap is not None:
                        cap.release()
                        cap = None
                    indice = self._pedido
                    if indice is None:
                        self.camara = self.APAGADA
                    else:
                        cap = abrir_camara(indice, 1280, 720)
                        if cap.isOpened():
                            self.camara, fallos = self.ACTIVA, 0
                        else:
                            cap.release()
                            cap = None
                            self.error = f"No pude abrir la cámara {indice + 1}."
                            self.camara = self.FALLO
                if cap is None:
                    self._despertar.wait(0.1)
                    self._despertar.clear()
                    continue

                ok, frame = cap.read()
                if not ok:
                    fallos += 1
                    if fallos > 40:
                        cap.release()
                        cap = None
                        self.error = "La cámara dejó de mandar imagen."
                        self.camara = self.FALLO
                    continue
                fallos = 0
                frame = cv2.flip(frame, 1)
                alto, ancho = frame.shape[:2]
                escala = ANCHO_DETECCION / ancho
                chico = cv2.resize(frame, (ANCHO_DETECCION, int(alto * escala)),
                                   interpolation=cv2.INTER_AREA)
                lectura = lector.leer(chico)
                if lectura.puntos is not None:
                    dibujar_mano(frame, lectura.puntos / escala)
                imagen = recortar_centro(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), self.proporcion)
                numero += 1
                with self._candado:
                    self._cuadro = Cuadro(numero, imagen, lectura)
                cuenta += 1
                ahora = time.perf_counter()
                if ahora - marca >= 1.0:
                    self.cuadros_por_segundo = cuenta / (ahora - marca)
                    marca, cuenta = ahora, 0
        finally:
            if cap is not None:
                cap.release()
            lector.cerrar()


@dataclass
class VistaCamara:
    indice: int
    imagen: np.ndarray | None = None   # RGB chica para la vista previa


def _abrir_para_vista(indice: int):
    backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
    cap = cv2.VideoCapture(indice, backend)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
    return cap


class BuscadorCamaras(threading.Thread):
    """Encuentra las cámaras conectadas y mantiene una vista previa de cada una."""

    def __init__(self, maximo: int = 5, proporcion: float = 16 / 9, ancho_vista: int = 400):
        super().__init__(daemon=True, name="BuscadorCamaras")
        self.maximo = maximo
        self.proporcion = proporcion
        self.ancho_vista = ancho_vista
        self.buscando = True
        self._vistas: list[VistaCamara] = []
        self._candado = threading.Lock()
        self._parar = threading.Event()

    @property
    def vistas(self) -> list[VistaCamara]:
        with self._candado:
            return list(self._vistas)

    def cerrar(self):
        """Suelta todas las cámaras (espera a que el hilo termine)."""
        self._parar.set()
        if self.is_alive():
            self.join(timeout=3)

    def run(self):
        abiertas = []
        try:
            seguidas_sin_camara = 0
            for indice in range(self.maximo):
                if self._parar.is_set():
                    break
                cap = _abrir_para_vista(indice)
                ok = False
                if cap.isOpened():
                    for _ in range(8):           # algunas cámaras mandan cuadros negros al inicio
                        ok, frame = cap.read()
                        if ok and frame is not None and frame.mean() > 2:
                            break
                if ok:
                    seguidas_sin_camara = 0
                    vista = VistaCamara(indice, self._miniatura(frame))
                    abiertas.append((vista, cap))
                    with self._candado:
                        self._vistas.append(vista)
                else:
                    cap.release()
                    seguidas_sin_camara += 1
                    if seguidas_sin_camara >= 2 and indice >= 1:
                        break
            self.buscando = False
            while not self._parar.is_set() and abiertas:
                for vista, cap in abiertas:
                    ok, frame = cap.read()
                    if ok:
                        vista.imagen = self._miniatura(frame)
                time.sleep(0.005)
        finally:
            self.buscando = False
            for _, cap in abiertas:
                cap.release()

    def _miniatura(self, frame: np.ndarray) -> np.ndarray:
        frame = cv2.flip(frame, 1)
        recorte = recortar_centro(frame, self.proporcion)
        alto = int(self.ancho_vista / self.proporcion)
        chica = cv2.resize(recorte, (self.ancho_vista, alto), interpolation=cv2.INTER_AREA)
        return np.ascontiguousarray(cv2.cvtColor(chica, cv2.COLOR_BGR2RGB))
