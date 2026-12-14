"""
Adaptador de reglas_lsm.py para el juego: niveles 1 y 2 + estabilización.

- Niveles: nivel 1 vocales, nivel 2 sílabas. Cada nivel es una canción: la fila aparece en el
  cartel, el micrófono brinca sobre la que toca y el jugador tiene unos beats para hacer la seña.
- Estabilización: una letra cuenta solo si se sostiene TIEMPO_FIJAR_SEG (variable de entorno);
  en el nivel 2 la consonante y la vocal se juntan en una sílaba.
- Cámara + MediaPipe: un hilo lee la cámara y reconoce la seña sin trabar la ventana, y otro
  busca las cámaras conectadas para elegir con cuál jugar.

reglas_lsm.py no se modifica: aquí solo se usa.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from dataclasses import dataclass, field

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from reglas_lsm import (CONSONANTES, VOCALES, ArmadorSilabas, ConfirmadorLetra, Lectura,  # noqa: E402
                        LectorLSM, abrir_camara, dibujar_mano)


# ============================================================================
# Niveles 1 y 2: la canción, los turnos y el puntaje
# ============================================================================
BEATS_CUENTA = 4          # cuenta regresiva antes de la primera fila
BEATS_INTRO_FILA = 4      # compás para leer la fila nueva antes de empezar
BEATS_CIERRE = 4          # compás final antes de los resultados
VENTANA_PERFECTO = 0.5    # primera mitad del turno = PERFECTO
PUNTOS = {"perfecto": 50, "bien": 20, "fallo": 0}
COMBO_POR_NIVEL = 5       # cada 5 aciertos seguidos sube el multiplicador
MULTIPLICADOR_MAXIMO = 4


@dataclass(frozen=True)
class Nivel:
    numero: int
    nombre: str
    descripcion: str
    pista: str                         # música (ver ui/audio.py)
    beats_por_objetivo: int
    filas: tuple[tuple[str, ...], ...]
    letras: tuple[str, ...]            # letras que debe aceptar el detector


NIVELES = (
    Nivel(1, "Vocales", "Haz cada vocal mientras el micrófono brinca sobre ella.", "nivel1", 4,
          (("A", "E", "I", "O", "U"), ("U", "O", "I", "E", "A"),
           ("A", "I", "U", "E", "O"), ("E", "A", "O", "U", "I")),
          VOCALES),
    Nivel(2, "Sílabas", "Haz la consonante y luego la vocal: M + A = MA.", "nivel2", 8,
          tuple(tuple(c + v for v in VOCALES) for c in ("M", "P", "L", "S", "T")),
          CONSONANTES + VOCALES),
)


@dataclass(frozen=True)
class Objetivo:
    texto: str
    fila: int
    posicion: int
    inicio: float      # beat en que empieza su turno
    fin: float         # beat en que termina


@dataclass(frozen=True)
class Evento:
    tipo: str          # "fila", "turno", "fallo" o "fin"
    indice: int = -1


@dataclass(frozen=True)
class Acierto:
    juicio: str        # "perfecto" o "bien"
    puntos: int
    multiplicador: int
    combo: int


def armar_coreografia(nivel: Nivel) -> tuple[list[Objetivo], list[float], float]:
    """Regresa los objetivos, el beat en que aparece cada fila y el beat final."""
    objetivos, inicios_fila = [], []
    beat = float(BEATS_CUENTA)
    for f, fila in enumerate(nivel.filas):
        inicios_fila.append(beat)
        beat += BEATS_INTRO_FILA
        for p, texto in enumerate(fila):
            objetivos.append(Objetivo(texto, f, p, beat, beat + nivel.beats_por_objetivo))
            beat += nivel.beats_por_objetivo
    return objetivos, inicios_fila, beat + BEATS_CIERRE


@dataclass
class Cancion:
    nivel: Nivel
    objetivos: list[Objetivo] = field(init=False)
    inicios_fila: list[float] = field(init=False)
    beat_final: float = field(init=False)
    juicios: dict[int, str] = field(default_factory=dict)
    puntaje: int = 0
    combo: int = 0
    combo_maximo: int = 0
    terminada: bool = False
    _ultimo_beat: float = -1e9

    def __post_init__(self):
        self.objetivos, self.inicios_fila, self.beat_final = armar_coreografia(self.nivel)

    # ---- consultas ---------------------------------------------------------
    def indice_en(self, beat: float) -> int | None:
        for i, o in enumerate(self.objetivos):
            if o.inicio <= beat < o.fin:
                return i
        return None

    def fila_en(self, beat: float) -> int | None:
        fila = None
        for f, inicio in enumerate(self.inicios_fila):
            if beat >= inicio:
                fila = f
        return fila

    def objetivos_de_fila(self, fila: int) -> list[tuple[int, Objetivo]]:
        return [(i, o) for i, o in enumerate(self.objetivos) if o.fila == fila]

    @property
    def multiplicador(self) -> int:
        return min(MULTIPLICADOR_MAXIMO, 1 + self.combo // COMBO_POR_NIVEL)

    def conteo(self) -> dict[str, int]:
        valores = list(self.juicios.values())
        return {j: valores.count(j) for j in ("perfecto", "bien", "fallo")}

    @property
    def precision(self) -> float:
        c = self.conteo()
        return (c["perfecto"] + 0.6 * c["bien"]) / max(len(self.objetivos), 1)

    @property
    def calificacion(self) -> str:
        p = self.precision
        for letra, minimo in (("S", 0.95), ("A", 0.85), ("B", 0.7), ("C", 0.5)):
            if p >= minimo:
                return letra
        return "D"

    # ---- avance ------------------------------------------------------------
    def actualizar(self, beat: float) -> list[Evento]:
        """Avanza el reloj y avisa qué pasó desde la última llamada."""
        eventos = []
        anterior, self._ultimo_beat = self._ultimo_beat, beat
        for f, inicio in enumerate(self.inicios_fila):
            if anterior < inicio <= beat:
                eventos.append(Evento("fila", f))
        for i, o in enumerate(self.objetivos):
            if anterior < o.inicio <= beat:
                eventos.append(Evento("turno", i))
            if anterior < o.fin <= beat and i not in self.juicios:
                self.juicios[i] = "fallo"
                self.combo = 0
                eventos.append(Evento("fallo", i))
        if not self.terminada and beat >= self.beat_final:
            self.terminada = True
            eventos.append(Evento("fin"))
        return eventos

    def acertar(self, beat: float) -> Acierto | None:
        """El jugador hizo la seña correcta en este beat."""
        i = self.indice_en(beat)
        if i is None or i in self.juicios:
            return None
        o = self.objetivos[i]
        fraccion = (beat - o.inicio) / (o.fin - o.inicio)
        juicio = "perfecto" if fraccion <= VENTANA_PERFECTO else "bien"
        self.juicios[i] = juicio
        self.combo += 1
        self.combo_maximo = max(self.combo_maximo, self.combo)
        multiplicador = self.multiplicador
        puntos = PUNTOS[juicio] * multiplicador
        self.puntaje += puntos
        return Acierto(juicio, puntos, multiplicador, self.combo)


# ============================================================================
# Estabilización: de lo que ve la cámara a lo que pide el nivel
# ============================================================================
TIEMPO_FIJAR_SEG_DEFECTO = 0.25   # los detectores de práctica usan 0.4 s; el juego va al ritmo
ESPERA_VOCAL = 3.0                # segundos para hacer la vocal después de la consonante


def tiempo_fijar_seg() -> float:
    """Segundos que hay que sostener una seña para que cuente (variable TIEMPO_FIJAR_SEG)."""
    try:
        valor = float(os.environ.get("TIEMPO_FIJAR_SEG", TIEMPO_FIJAR_SEG_DEFECTO))
    except ValueError:
        print(f"[aviso] TIEMPO_FIJAR_SEG no es un número; uso {TIEMPO_FIJAR_SEG_DEFECTO}")
        valor = TIEMPO_FIJAR_SEG_DEFECTO
    return min(max(valor, 0.1), 1.0)


def cuadros_para_fijar(cuadros_por_segundo: float) -> int:
    """Cuántos cuadros seguidos son TIEMPO_FIJAR_SEG con la cámara actual."""
    return max(3, min(8, round((cuadros_por_segundo or 15) * tiempo_fijar_seg())))


@dataclass(frozen=True)
class Resultado:
    tipo: str          # "acierto", "consonante" o "error"
    mensaje: str = ""


class AdaptadorNivel:
    """Estabiliza las letras de reglas_lsm y las compara con el objetivo del turno.

    Nivel 1: la vocal confirmada debe ser la del turno.
    Nivel 2: primero la consonante y luego la vocal (ArmadorSilabas) forman la sílaba.
    """

    def __init__(self, nivel: Nivel):
        self.nivel = nivel
        self.confirmador = ConfirmadorLetra(4, 1 if nivel.numero == 1 else 2, permitidas=nivel.letras)
        self.armador = ArmadorSilabas(ESPERA_VOCAL)
        self.consonante_ok = False
        self._ignorar: set[str] = set()
        self._ignorar_hasta = -1.0

    @property
    def progreso(self) -> float:
        """Qué tanto falta para confirmar la letra que se está sosteniendo (0 a 1)."""
        return self.confirmador.progreso

    @property
    def consonante(self) -> str | None:
        return self.armador.consonante

    def tiempo_restante(self, ahora: float) -> float:
        return self.armador.tiempo_restante(ahora)

    def nuevo_turno(self, anterior: str, beat: float, cuadros_por_segundo: float):
        """Al empezar un turno se ignora, durante un beat, la seña del turno anterior."""
        self._ignorar = set(anterior)
        self._ignorar_hasta = beat + 1.0
        self.confirmador.frames = cuadros_para_fijar(cuadros_por_segundo)
        self.reiniciar()

    def reiniciar(self):
        self.confirmador.reiniciar()
        self.armador.limpiar()
        self.consonante_ok = False

    def leer(self, letra_cruda: str | None, objetivo: str | None, beat: float, ahora: float) -> Resultado | None:
        """Procesa una lectura de la cámara. `objetivo` es None si no hay turno abierto."""
        letra = self.confirmador.actualizar(letra_cruda)
        if not letra or objetivo is None:
            return None
        if letra in self._ignorar and beat < self._ignorar_hasta:
            return None
        if self.nivel.numero == 1:
            if letra == objetivo:
                return Resultado("acierto")
            return Resultado("error", f"Esa es la {letra}, busca la {objetivo}")

        self.armador.caducar(ahora)
        consonante, vocal = objetivo[0], objetivo[1]
        if letra in CONSONANTES:
            if letra != consonante:
                self.armador.limpiar()
                self.consonante_ok = False
                return Resultado("error", f"Esa es la {letra}, empieza con la {consonante}")
            self.armador.agregar(letra, ahora)
            if self.consonante_ok:
                return None
            self.consonante_ok = True
            return Resultado("consonante")
        if letra in VOCALES:
            silaba = self.armador.agregar(letra, ahora)
            self.consonante_ok = False
            if silaba == objetivo:
                self.armador.limpiar()
                return Resultado("acierto")
            if silaba and len(silaba) == 2:
                return Resultado("error", f"Hiciste {silaba}, busca {objetivo}")
            return Resultado("error", f"Primero la {consonante}, luego la {vocal}")
        return None


# ============================================================================
# Cámara + MediaPipe (hilos, para no trabar la ventana)
# ============================================================================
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
    """Carga MediaPipe + el modelo al abrir el juego y, con una cámara asignada, reconoce la seña."""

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
