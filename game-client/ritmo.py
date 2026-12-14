"""
Reglas del juego de ritmo, sin pantalla ni cámara (se pueden probar solas).

Cada nivel es una canción: la fila de sílabas aparece en el cartel, el micrófono va
brincando sobre la que toca y el jugador tiene unos beats para hacer la seña.
Entre más rápido la haga dentro de su turno, mejor juicio.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from reglas_lsm import CONSONANTES, VOCALES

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
    pista: str                         # música (ver audio.PISTAS)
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
