"""
Música y efectos de Bars & Sings, sintetizados con numpy al arrancar (no hay archivos de audio).

La música es un loop de hip-hop (boom bap) a un tempo fijo; el juego lee el beat actual con
`Audio.beat` para que todo (cuenta regresiva, objetivos, animaciones) vaya a ritmo.
"""
from __future__ import annotations

import threading
import time

import numpy as np
import pygame

SR = 44100
LATENCIA = 0.05          # segundos que tarda en oírse lo que se manda a la tarjeta de sonido
VOLUMEN_MUSICA = 0.55
_rng = np.random.default_rng(23)


# ============================================================================
# Bloques de síntesis
# ============================================================================
def _t(n: int) -> np.ndarray:
    return np.arange(n) / SR


def _n(segundos: float) -> int:
    return int(segundos * SR)


def _filtro(x: np.ndarray, bajo: float | None = None, alto: float | None = None,
            orden: int = 2) -> np.ndarray:
    """Pasa-altos (bajo) y/o pasa-bajos (alto) suaves, en el dominio de la frecuencia."""
    espectro = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    h = np.ones_like(f)
    if alto:
        h /= np.sqrt(1 + (f / alto) ** (2 * orden))
    if bajo:
        h /= np.sqrt(1 + (bajo / np.maximum(f, 1e-3)) ** (2 * orden))
    return np.fft.irfft(espectro * h, len(x))


def _ruido(n: int) -> np.ndarray:
    return _rng.standard_normal(n)


def _nota(nombre: str) -> float:
    """'A4' -> 440 Hz. Admite sostenidos (C#4)."""
    escala = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2,
              "G#": -1, "A": 0, "A#": 1, "B": 2}
    letra, octava = nombre[:-1], int(nombre[-1])
    return 440.0 * 2 ** ((escala[letra] + 12 * (octava - 4)) / 12)


def bombo() -> np.ndarray:
    n = _n(0.5)
    t = _t(n)
    frecuencia = 44 + 100 * np.exp(-t * 30)
    cuerpo = np.sin(2 * np.pi * np.cumsum(frecuencia) / SR) * np.exp(-t * 6.5)
    golpe = _filtro(_ruido(n) * np.exp(-t * 400), bajo=1800) * 0.5
    return np.tanh(1.7 * (cuerpo + golpe)) * 0.95


def caja() -> np.ndarray:
    n = _n(0.32)
    t = _t(n)
    cuerpo = (np.sin(2 * np.pi * 185 * t) * 0.55 + np.sin(2 * np.pi * 330 * t) * 0.2) * np.exp(-t * 24)
    ruido = _filtro(_ruido(n), bajo=1200, alto=9000) * np.exp(-t * 15) * 0.75
    return np.tanh(1.4 * (cuerpo + ruido)) * 0.8


def palmada() -> np.ndarray:
    n = _n(0.3)
    t = _t(n)
    base = _filtro(_ruido(n), bajo=900, alto=5500)
    env = np.exp(-t * 20) * 0.6
    for retraso in (0.0, 0.009, 0.018):
        i = _n(retraso)
        env[i:] += np.exp(-t[:n - i] * 260)
    return base * env * 0.45


def platillo(abierto: bool = False) -> np.ndarray:
    n = _n(0.35 if abierto else 0.07)
    t = _t(n)
    return _filtro(_ruido(n), bajo=7000) * np.exp(-t * (9 if abierto else 75)) * 0.4


def maraca() -> np.ndarray:
    n = _n(0.09)
    t = _t(n)
    env = np.minimum(t / 0.012, 1) * np.exp(-t * 45)
    return _filtro(_ruido(n), bajo=5000, alto=12000) * env * 0.22


def bajo(frecuencia: float, duracion: float) -> np.ndarray:
    n = _n(duracion)
    t = _t(n)
    onda = np.sin(2 * np.pi * frecuencia * t) + 0.3 * np.sin(2 * np.pi * 2 * frecuencia * t)
    env = np.minimum(t / 0.006, 1) * np.exp(-t * 2.2)
    env[-_n(0.02):] *= np.linspace(1, 0, _n(0.02))
    return np.tanh(1.8 * onda * env) * 0.5


def piano_electrico(frecuencias: list[float], duracion: float) -> np.ndarray:
    n = _n(duracion)
    t = _t(n)
    y = np.zeros(n)
    for f in frecuencias:
        f *= 2 ** (_rng.uniform(-3, 3) / 1200)        # leve desafinación, suena más cálido
        y += (np.sin(2 * np.pi * f * t)
              + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3)
              + 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 5)
              + 0.06 * np.sin(2 * np.pi * 7.02 * f * t) * np.exp(-t * 12)) * np.exp(-t * 1.3)
    y *= 1 + 0.12 * np.sin(2 * np.pi * 4.6 * t)        # trémolo
    env = np.minimum(t / 0.004, 1)
    env[-_n(0.05):] *= np.linspace(1, 0, _n(0.05))
    return _filtro(y * env / max(len(frecuencias), 1), alto=5200) * 0.55


def pulso_sintetico(frecuencia: float, duracion: float) -> np.ndarray:
    """Pluck brillante para arpegios del nivel 2."""
    n = _n(duracion)
    t = _t(n)
    onda = sum(np.sin(2 * np.pi * k * frecuencia * t) / k for k in range(1, 9))
    return _filtro(onda * np.exp(-t * 9), alto=4200) * 0.22


def crujido(n: int) -> np.ndarray:
    """Ruido de disco de vinilo."""
    y = _filtro(_ruido(n), alto=6000) * 0.006
    clics = _rng.random(n) < 28 / SR
    y[clics] += _rng.uniform(-0.25, 0.25, clics.sum())
    return _filtro(y, bajo=600)


# ============================================================================
# Pistas (loops de 4 compases)
# ============================================================================
ACORDES = {
    "Am7": ["A2", "C4", "E4", "G4"], "Dm7": ["D3", "F4", "A4", "C5"], "G7": ["G2", "B3", "D4", "F4"],
    "Cmaj7": ["C3", "E4", "G4", "B4"], "Fmaj7": ["F2", "A3", "C4", "E4"], "Em7": ["E2", "G3", "B3", "D4"],
    "Am9": ["A2", "C4", "E4", "G4", "B4"], "F": ["F2", "A3", "C4", "F4"], "C": ["C3", "E4", "G4", "C5"],
    "G": ["G2", "B3", "D4", "G4"],
}

PISTAS = {
    # nombre: bpm, progresión, bombo, caja, platillos, maraca, punteos, crujido, volumen de acordes
    "menu": dict(bpm=84, acordes=["Am7", "Dm7", "G7", "Cmaj7"], bombo=[0, 10], bombo_extra=[0, 7, 10],
                 caja=[4, 12], platillos=range(0, 16, 2), abierto=[], maraca=False, arpegio=False,
                 crujido=True, golpes_acorde=[0, 8]),
    "nivel1": dict(bpm=90, acordes=["Fmaj7", "Em7", "Dm7", "Cmaj7"], bombo=[0, 7, 10], bombo_extra=[0, 3, 7, 10],
                   caja=[4, 12], platillos=range(16), abierto=[14], maraca=False, arpegio=False,
                   crujido=True, golpes_acorde=[0, 6, 11]),
    "nivel2": dict(bpm=90, acordes=["Am9", "F", "C", "G"], bombo=[0, 7, 10, 13], bombo_extra=[0, 3, 7, 10],
                   caja=[4, 12], platillos=range(16), abierto=[6, 14], maraca=True, arpegio=True,
                   crujido=False, golpes_acorde=[0, 6, 11]),
}


def construir_pista(nombre: str) -> tuple[np.ndarray, float]:
    p = PISTAS[nombre]
    bpm = p["bpm"]
    seg_beat = 60 / bpm
    paso = seg_beat / 4
    swing = 0.14 * paso
    compases = len(p["acordes"])
    largo = round(compases * 4 * seg_beat * SR)
    cola = _n(2.5)
    izq = np.zeros(largo + cola)
    der = np.zeros(largo + cola)

    def poner(muestra, segundo, ganancia=1.0, paneo=0.0):
        i = int(segundo * SR)
        fin = min(i + len(muestra), len(izq))
        izq[i:fin] += muestra[:fin - i] * ganancia * (1 - max(paneo, 0))
        der[i:fin] += muestra[:fin - i] * ganancia * (1 + min(paneo, 0))

    def momento(compas, paso16):
        extra = swing if paso16 % 2 else 0.0
        return compas * 4 * seg_beat + paso16 * paso + extra

    s_bombo, s_caja, s_palma = bombo(), caja(), palmada()
    s_hat, s_hat_ab, s_maraca = platillo(), platillo(True), maraca()
    for c, nombre_acorde in enumerate(p["acordes"]):
        notas = ACORDES[nombre_acorde]
        raiz = _nota(notas[0])
        patron_bombo = p["bombo_extra"] if c % 2 else p["bombo"]
        for s in patron_bombo:
            poner(s_bombo, momento(c, s), 0.95 if s == 0 else 0.75)
            poner(bajo(raiz if s != 10 else raiz * 1.5, paso * 3.2), momento(c, s), 0.8)
        for s in p["caja"]:
            poner(s_caja, momento(c, s), 0.8)
            poner(s_palma, momento(c, s) + 0.004, 0.6, paneo=0.2)
        for s in p["platillos"]:
            if s in p["abierto"] and c % 2:
                poner(s_hat_ab, momento(c, s), 0.5, paneo=0.35)
                continue
            acento = 1.0 if s % 4 == 0 else (0.7 if s % 2 == 0 else 0.45)
            poner(s_hat, momento(c, s), 0.55 * acento * _rng.uniform(0.85, 1.0), paneo=0.35)
        if p["maraca"]:
            for s in range(16):
                poner(s_maraca, momento(c, s), 0.8 if s % 2 else 0.5, paneo=-0.4)
        frecuencias = [_nota(x) for x in notas[1:]]
        for s in p["golpes_acorde"]:
            dur = paso * (7 if s == 0 else 4)
            acorde = piano_electrico(frecuencias, dur)
            poner(acorde, momento(c, s), 0.9 if s == 0 else 0.6, paneo=-0.15)
            poner(acorde, momento(c, s) + 0.013, 0.35, paneo=0.6)  # un poco de amplitud estéreo
        if p["arpegio"]:
            orden = [0, 1, 2, 3, 2, 1, 0, 2]
            for k, s in enumerate(range(0, 16, 2)):
                f = frecuencias[orden[k] % len(frecuencias)] * 2
                poner(pulso_sintetico(f, paso * 2), momento(c, s), 0.7, paneo=0.25 if k % 2 else -0.25)

    # lo que sobra después del final se suma al principio: el loop no tiene cortes
    izq[:cola] += izq[largo:]
    der[:cola] += der[largo:]
    izq, der = izq[:largo], der[:largo]
    if p["crujido"]:
        c = crujido(largo)
        izq += c
        der += np.roll(c, 977)
    estereo = np.stack([izq, der], axis=1)
    estereo = np.tanh(estereo * 1.1)
    estereo *= 0.89 / max(np.abs(estereo).max(), 1e-6)
    return estereo, bpm


# ============================================================================
# Efectos
# ============================================================================
def _triangular(f, t):
    return 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * t))


def _tono(frecuencias, dur_nota, timbre="triangular", caida=18.0, solapar=1.0):
    total = _n(dur_nota * (len(frecuencias) - 1) * solapar + dur_nota * 3)
    y = np.zeros(total)
    for i, f in enumerate(frecuencias):
        n = _n(dur_nota * 3)
        t = _t(n)
        onda = _triangular(f, t) if timbre == "triangular" else np.sin(2 * np.pi * f * t)
        inicio = _n(i * dur_nota * solapar)
        y[inicio:inicio + n] += onda * np.exp(-t * caida) * np.minimum(t / 0.003, 1)
    return y


def efecto_mover():
    n = _n(0.06)
    t = _t(n)
    return (np.sin(2 * np.pi * 1500 * t) * 0.6 + np.sin(2 * np.pi * 3000 * t) * 0.25) * np.exp(-t * 70) * 0.5


def efecto_aceptar():
    return _tono([_nota("E5"), _nota("B5"), _nota("E6")], 0.06, caida=14) * 0.35


def efecto_volver():
    return _tono([_nota("B5"), _nota("E5")], 0.07, caida=16) * 0.3


def efecto_perfecto():
    notas = [_nota(x) for x in ("C6", "E6", "G6", "C7")]
    y = _tono(notas, 0.045, timbre="seno", caida=9)
    brillo = _filtro(_ruido(len(y)), bajo=9000) * np.exp(-_t(len(y)) * 10) * 0.08
    return (y * 0.4 + brillo)


def efecto_bien():
    return _tono([_nota("G5"), _nota("C6")], 0.06, timbre="seno", caida=11) * 0.38


def efecto_consonante():
    n = _n(0.12)
    t = _t(n)
    return np.sin(2 * np.pi * 880 * t) * np.exp(-t * 35) * 0.35


def efecto_error():
    n = _n(0.22)
    t = _t(n)
    f = 210 - 90 * t / t[-1]
    return np.tanh(2 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-t * 16) * 0.3


def efecto_scratch():
    """Raspón de disco: un ruido con tono que va y viene a distinta velocidad."""
    n = _n(0.32)
    t = _t(n)
    fuente_n = _n(0.6)
    fuente = _filtro(_ruido(fuente_n), bajo=250, alto=3200) + 0.6 * np.sin(2 * np.pi * 420 * _t(fuente_n))
    velocidad = 1.6 * np.sin(2 * np.pi * 3.2 * t) + 0.25
    posicion = np.clip(np.cumsum(np.abs(velocidad)) * (fuente_n * 0.5 / n), 0, fuente_n - 2)
    y = np.interp(posicion, np.arange(fuente_n), fuente) * np.abs(velocidad) / 1.85
    env = np.minimum(t / 0.01, 1) * np.minimum((t[-1] - t) / 0.04, 1)
    return np.tanh(1.5 * y * env) * 0.4


def efecto_click(alto=False):
    n = _n(0.08)
    t = _t(n)
    f = 2400 if alto else 1800
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t * 110) * 0.55


def efecto_bocina():
    """Bocina de aire, clásica del hip-hop."""
    n = _n(0.9)
    t = _t(n)
    f0 = _nota("A#4") * (1 - 0.03 * np.clip((t - 0.6) / 0.3, 0, 1))
    fase = 2 * np.pi * np.cumsum(f0) / SR
    onda = sum(np.sin(k * fase) / k for k in range(1, 22))
    onda += sum(np.sin(k * fase * 1.007) / k for k in range(1, 22)) * 0.8
    onda += 0.4 * sum(np.sin(k * fase * 0.5) / k for k in range(1, 12))
    env = np.zeros(n)
    for a, b in ((0.0, 0.12), (0.16, 0.28), (0.34, 0.86)):
        tramo = (t >= a) & (t < b)
        env[tramo] = np.minimum((t[tramo] - a) / 0.01, 1) * np.minimum((b - t[tramo]) / 0.02, 1)
    return np.tanh(1.6 * _filtro(onda * env, bajo=300, alto=4500) * 0.35) * 0.5


def efecto_aplausos(duracion=2.4):
    n = _n(duracion)
    t = _t(n)
    y = np.zeros(n)
    densidad = np.sin(np.pi * np.clip(t / duracion, 0, 1)) ** 0.6
    palma_n = _n(0.02)
    for _ in range(int(320 * duracion)):
        i = int(_rng.uniform(0, n - palma_n))
        if _rng.random() > densidad[i]:
            continue
        y[i:i + palma_n] += _ruido(palma_n) * np.exp(-_t(palma_n) * 250) * _rng.uniform(0.2, 0.6)
    y = _filtro(y, bajo=700, alto=6000)
    gentio = _filtro(_ruido(n), bajo=200, alto=1400) * densidad * 0.18
    return (y * 0.6 + gentio) * 0.6


def efecto_fanfarria():
    y = np.zeros(_n(1.6))
    for inicio, acorde, dur in ((0.0, ("C5", "E5", "G5"), 0.12), (0.16, ("C5", "E5", "G5"), 0.12),
                                 (0.32, ("C5", "F5", "A5"), 0.12), (0.5, ("E5", "G5", "C6"), 0.8)):
        n = _n(dur + 0.25)
        t = _t(n)
        parte = np.zeros(n)
        for nota in acorde:
            f = _nota(nota)
            parte += sum(np.sin(2 * np.pi * k * f * t) / k for k in range(1, 10))
        env = np.minimum(t / 0.015, 1) * np.where(t < dur, 1.0, np.exp(-(t - dur) * 14))
        i = _n(inicio)
        y[i:i + n] += _filtro(parte * env, alto=3800) * 0.12
    return np.tanh(y * 1.4) * 0.6


def efecto_barrido(subiendo=True):
    n = _n(0.25)
    t = _t(n)
    f = np.linspace(400, 2400, n) if subiendo else np.linspace(2400, 400, n)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15 + _filtro(_ruido(n), bajo=1500) * 0.1
    return y * np.sin(np.pi * t / t[-1]) * 0.6


EFECTOS = {
    "mover": efecto_mover, "aceptar": efecto_aceptar, "volver": efecto_volver,
    "perfecto": efecto_perfecto, "bien": efecto_bien, "consonante": efecto_consonante,
    "error": efecto_error, "fallo": efecto_scratch, "click": efecto_click,
    "click_alto": lambda: efecto_click(alto=True), "bocina": efecto_bocina,
    "aplausos": efecto_aplausos, "fanfarria": efecto_fanfarria,
    "pausa": lambda: efecto_barrido(False), "reanudar": lambda: efecto_barrido(True),
}


def _a_sonido(muestras: np.ndarray) -> pygame.mixer.Sound | None:
    if pygame.mixer.get_init() is None:      # el juego ya se cerró mientras se preparaba
        return None
    canales = pygame.mixer.get_init()[2]
    if muestras.ndim == 1:
        muestras = np.stack([muestras, muestras], axis=1)
    if canales == 1:
        muestras = muestras.mean(axis=1)
    elif canales > 2:
        muestras = np.concatenate([muestras, np.zeros((len(muestras), canales - 2))], axis=1)
    datos = (np.clip(muestras, -1, 1) * 32767).astype(np.int16)
    return pygame.sndarray.make_sound(np.ascontiguousarray(datos))


# ============================================================================
# Reproductor
# ============================================================================
class Audio:
    """Toca música en loop y efectos. Si no hay tarjeta de sonido, el juego sigue en silencio."""

    def __init__(self):
        self.activo = pygame.mixer.get_init() is not None
        self._sonidos: dict[str, pygame.mixer.Sound] = {}
        self._pistas: dict[str, tuple[pygame.mixer.Sound | None, float]] = {}
        self._candado = threading.Lock()
        self.pista_actual: str | None = None
        self.bpm = 84.0
        self._inicio = time.perf_counter()
        self._pausado_en: float | None = None
        self._canal = None
        if self.activo:
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)
            self._canal = pygame.mixer.Channel(0)
            for nombre, funcion in EFECTOS.items():
                self._sonidos[nombre] = _a_sonido(funcion())
        self._preparar("menu")
        threading.Thread(target=self._preparar_resto, daemon=True).start()

    def _preparar(self, nombre: str):
        with self._candado:
            if nombre in self._pistas:
                return
        muestras, bpm = construir_pista(nombre)
        sonido = _a_sonido(muestras) if self.activo else None
        with self._candado:
            self._pistas[nombre] = (sonido, bpm)

    def _preparar_resto(self):
        for nombre in PISTAS:
            self._preparar(nombre)

    # ---- música ------------------------------------------------------------
    def tocar(self, nombre: str, fundido_ms: int = 0):
        """Empieza la pista desde el beat 0."""
        self._preparar(nombre)
        sonido, bpm = self._pistas[nombre]
        self.pista_actual = nombre
        self.bpm = bpm
        self._pausado_en = None
        if self._canal and sonido:
            self._canal.stop()
            self._canal.set_volume(VOLUMEN_MUSICA)
            self._canal.play(sonido, loops=-1, fade_ms=fundido_ms)
        self._inicio = time.perf_counter()

    def asegurar(self, nombre: str):
        """Toca la pista solo si no está sonando ya."""
        if self.pista_actual != nombre or self._pausado_en is not None:
            self.tocar(nombre, fundido_ms=400)

    def detener(self, fundido_ms: int = 600):
        if self._canal:
            self._canal.fadeout(fundido_ms)
        self.pista_actual = None

    def pausar(self):
        if self._pausado_en is None:
            self._pausado_en = time.perf_counter()
            if self._canal:
                self._canal.pause()

    def reanudar(self):
        if self._pausado_en is not None:
            self._inicio += time.perf_counter() - self._pausado_en
            self._pausado_en = None
            if self._canal:
                self._canal.unpause()

    @property
    def segundos(self) -> float:
        ahora = self._pausado_en if self._pausado_en is not None else time.perf_counter()
        return ahora - self._inicio - LATENCIA

    @property
    def beat(self) -> float:
        return self.segundos * self.bpm / 60

    # ---- efectos -----------------------------------------------------------
    def efecto(self, nombre: str, volumen: float = 1.0):
        sonido = self._sonidos.get(nombre)
        if sonido:
            canal = sonido.play()
            if canal:
                canal.set_volume(volumen)
