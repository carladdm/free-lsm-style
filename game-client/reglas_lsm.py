"""
Reglas geométricas para reconocer el abecedario de la Lengua de Señas Mexicana (LSM)
a partir de los 21 puntos (landmarks) de MediaPipe Hands. No hay entrenamiento:
todo sale de ángulos, distancias y orientaciones de la mano.

Numeración de MediaPipe:
    0 muñeca
    1-4   pulgar   (CMC, MCP, IP, punta)
    5-8   índice   (MCP, PIP, DIP, punta)
    9-12  medio
    13-16 anular
    17-20 meñique

Si una letra no te sale bien, abre el panel de depuración (tecla D), mira los
valores con tu mano y ajusta los números del diccionario UMBRALES.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

DEDOS = {
    "indice": (5, 6, 7, 8),
    "medio": (9, 10, 11, 12),
    "anular": (13, 14, 15, 16),
    "menique": (17, 18, 19, 20),
}
NOMBRES = list(DEDOS)

# Distancias en "tamaños de mano" (muñeca -> nudillo del medio = 1.0); ángulos en grados.
UMBRALES = {
    "dedo_recto_max": 55,   # flexión PIP + DIP máxima para que un dedo cuente como recto
    "mcp_recto_max": 50,    # flexión máxima en el nudillo para que cuente como extendido
    "toque": 0.32,          # dos puntas "se tocan" si están más cerca que esto
    "pulgar_fuera": 0.45,   # punta del pulgar lejos del nudillo del índice...
    "pulgar_fuera_u": 1.15, # ...y por fuera del índice (no cruzado sobre la palma) = pulgar abierto
    "separacion_v": 1.45,   # (puntas índice-medio) / (nudillos índice-medio): V si es mayor, U si no
    "puntas_altas": 1.00,   # altura media de las puntas: mano redondeada (C/O) vs puño (A/E/S/T)
    "angulo_l": 45,         # ángulo mínimo pulgar-índice para L
    "pulgar_lado_a": 0.95,  # posición lateral del pulgar: > esto = al costado del índice (A)
    "pulgar_t": 0.70,       # posición lateral mínima para T (pulgar entre índice y medio)
}

# Letras que salen solo con la forma de la mano
LETRAS_ESTATICAS = "A B C D E F G H I L M N O P R S T U V W Y".split()
# Letras que necesitan movimiento: (forma base, letra)
LETRAS_MOVIMIENTO = {"I": "J", "D": "Z", "N": "Ñ", "L": "LL", "R": "RR"}


def _angulo(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    c = float(np.dot(a, b) / (na * nb))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def _direccion(v: np.ndarray) -> str:
    """Dirección en la imagen (y crece hacia abajo)."""
    x, y = float(v[0]), float(v[1])
    if abs(y) >= abs(x):
        return "arriba" if y < 0 else "abajo"
    return "lado"


@dataclass
class Rasgos:
    flex_dedo: dict        # flexión PIP + DIP por dedo
    flex_mcp: dict         # flexión en el nudillo por dedo
    extendido: dict        # True/False por dedo
    pulgar_fuera: bool
    pulgar_u: float        # posición lateral de la punta del pulgar: 0 = meñique, 1 = índice
    pulgar_v: float        # altura de la punta del pulgar: 0 = muñeca, 1 = nudillos
    puntas_v: float        # altura media de las puntas de índice, medio y anular
    dir_mano: str
    dir_indice: str
    ang_pulgar_indice: float
    cruzados: bool         # índice cruzado sobre el medio (R)
    sep_im: float          # separación índice-medio
    puntos: np.ndarray
    tam_mano: float

    def d(self, a: int, b: int) -> float:
        """Distancia entre dos landmarks en tamaños de mano."""
        return float(np.linalg.norm(self.puntos[a] - self.puntos[b]) / self.tam_mano)

    def toca(self, a: int, b: int, factor: float = 1.0) -> bool:
        return self.d(a, b) < UMBRALES["toque"] * factor


def calcular_rasgos(mundo, imagen_px) -> Rasgos:
    """
    mundo:     (21, 3) coordenadas 3D de la mano (world landmarks de MediaPipe, en metros)
    imagen_px: (21, 2) coordenadas en píxeles de la imagen (para saber hacia dónde apunta)
    """
    p = np.asarray(mundo, dtype=float)
    img = np.asarray(imagen_px, dtype=float)
    tam = float(np.linalg.norm(p[9] - p[0])) or 1e-6

    flex_dedo, flex_mcp, ext = {}, {}, {}
    for nombre, (mcp, pip, dip, punta) in DEDOS.items():
        f_mcp = _angulo(p[mcp] - p[0], p[pip] - p[mcp])
        f_pip = _angulo(p[pip] - p[mcp], p[dip] - p[pip])
        f_dip = _angulo(p[dip] - p[pip], p[punta] - p[dip])
        flex_mcp[nombre] = f_mcp
        flex_dedo[nombre] = f_pip + f_dip
        ext[nombre] = (f_pip + f_dip) < UMBRALES["dedo_recto_max"] and f_mcp < UMBRALES["mcp_recto_max"]

    # Sistema de coordenadas propio de la mano (no depende de si es izquierda o derecha)
    eje_lat = p[5] - p[17]          # del meñique al índice
    eje_alt = p[9] - p[0]           # de la muñeca a los nudillos

    def lat(i):
        return float(np.dot(p[i] - p[17], eje_lat) / np.dot(eje_lat, eje_lat))

    def alt(i):
        return float(np.dot(p[i] - p[0], eje_alt) / np.dot(eje_alt, eje_alt))

    r = Rasgos(
        flex_dedo=flex_dedo,
        flex_mcp=flex_mcp,
        extendido=ext,
        pulgar_fuera=False,
        pulgar_u=lat(4),
        pulgar_v=alt(4),
        puntas_v=(alt(8) + alt(12) + alt(16)) / 3,
        dir_mano=_direccion(img[9] - img[0]),
        dir_indice=_direccion(img[8] - img[5]),
        ang_pulgar_indice=_angulo(p[4] - p[2], p[8] - p[5]),
        cruzados=lat(8) < lat(12) - 0.05,
        sep_im=float(np.linalg.norm(p[8] - p[12]) / (np.linalg.norm(p[5] - p[9]) or 1e-6)),
        puntos=p,
        tam_mano=tam,
    )
    r.pulgar_fuera = (r.d(4, 5) > UMBRALES["pulgar_fuera"]
                      and r.pulgar_u > UMBRALES["pulgar_fuera_u"])
    return r


def clasificar(r: Rasgos):
    """Regresa (letra o None, explicación corta)."""
    e = r.extendido
    patron = tuple(int(e[n]) for n in NOMBRES)
    U = UMBRALES

    # --- Cuatro dedos rectos ---
    if patron == (1, 1, 1, 1):
        if r.pulgar_fuera:
            return None, "mano abierta (no es letra)"
        return "B", "4 dedos rectos juntos, pulgar recogido"

    # --- Medio, anular y meñique rectos ---
    if patron == (0, 1, 1, 1):
        if r.toca(4, 8, 1.3):
            return "F", "índice toca al pulgar, 3 dedos arriba"
        return None, "3 dedos (medio, anular, meñique)"

    # --- Índice, medio y anular ---
    if patron == (1, 1, 1, 0):
        if r.dir_indice == "abajo":
            return "M", "3 dedos hacia abajo"
        return "W", "3 dedos arriba separados"

    # --- Índice y medio ---
    if patron == (1, 1, 0, 0):
        if r.dir_indice == "abajo":
            return "N", "2 dedos hacia abajo"
        if r.cruzados:
            return "R", "índice y medio cruzados"
        if r.dir_indice == "lado":
            return "H", "2 dedos juntos de lado"
        if (r.d(4, 10) < 0.35 or r.d(4, 11) < 0.35) and r.sep_im > U["separacion_v"]:
            return "P", "pulgar entre índice y medio"
        if r.sep_im > U["separacion_v"]:
            return "V", "2 dedos separados"
        return "U", "2 dedos juntos"

    # --- Solo índice ---
    if patron == (1, 0, 0, 0):
        if r.pulgar_fuera and r.ang_pulgar_indice > U["angulo_l"] and r.dir_indice == "arriba":
            return "L", "índice arriba + pulgar a un lado"
        if r.dir_indice == "lado":
            return "G", "índice apuntando de lado"
        return "D", "índice arriba, demás dedos con el pulgar"

    # --- Solo meñique ---
    if patron == (0, 0, 0, 1):
        if r.pulgar_fuera:
            return "Y", "pulgar y meñique"
        return "I", "solo meñique"

    # --- Ningún dedo recto ---
    if patron == (0, 0, 0, 0):
        if r.toca(4, 8) and r.puntas_v > U["puntas_altas"] - 0.10:
            return "O", "puntas juntas formando círculo"
        if r.puntas_v > U["puntas_altas"]:
            return "C", "mano curva en forma de C"
        # familia del puño: la posición del pulgar decide
        if r.pulgar_u > U["pulgar_lado_a"]:
            return "A", "puño, pulgar al costado"
        if r.pulgar_u > U["pulgar_t"] and r.d(4, 6) < 0.40:
            return "T", "pulgar entre índice y medio"
        d_puntas = (r.d(4, 8) + r.d(4, 12) + r.d(4, 16)) / 3
        d_pips = (r.d(4, 10) + r.d(4, 14)) / 2
        if d_puntas < d_pips:
            return "E", "puntas apoyadas sobre el pulgar"
        return "S", "puño, pulgar cruzado al frente"

    return None, f"combinación {patron} sin letra"