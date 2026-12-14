"""
Adaptador de reglas_lsm.py para el juego Free LSM Style.

Encapsula:
- Nivel 1: letras y vocales (detección estática).
- Nivel 2: sílabas cortas LSM (encadenamiento dinámico de letras).
- Estabilización de cuadros para evitar saltos de letra.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Optional

from reglas_lsm import (
    LETRAS_ESTATICAS,
    LETRAS_MOVIMIENTO,
    calcular_rasgos,
    clasificar,
)

# Umbral de estabilización: la letra debe mantenerse estable N segundos para contar.
TIEMPO_FIJAR_SEG = 0.4


class LSMAdepter:
    """
    Adaptador que convierte landmarks de MediaPipe en letras LSM estables
    para el bucle del juego.
    """

    def __init__(self, fijar_seg: float = TIEMPO_FIJAR_SEG):
        self.fijar_seg = fijar_seg
        self.historial: deque = deque()
        self.candidata: Optional[str] = None
        self.tiempo_candidata: float = 0.0
        self.ultima_letra_confirmada: Optional[str] = None

    def procesar_frame(self, mundo, imagen_px, ahora: Optional[float] = None) -> Optional[str]:
        """
        Recibe landmarks y devuelve una letra confirmada si se estabiliza,
        o None si aún no hay confirmación.
        """
        if ahora is None:
            ahora = time.monotonic()

        rasgos = calcular_rasgos(mundo, imagen_px)
        letra, _razon = clasificar(rasgos)

        # Filtrar letras que no sean estáticas ni válidas para movimiento base
        if letra is None:
            self.historial.clear()
            self.candidata = None
            return None

        # Si es una letra de movimiento base (I, D, N, L, R), se trata como candidata estática
        # hasta que el motor del juego decida si hay movimiento dinámico.
        if letra not in LETRAS_ESTATICAS and letra not in LETRAS_MOVIMIENTO.keys():
            self.historial.clear()
            self.candidata = None
            return None

        if letra != self.candidata:
            self.candidata = letra
            self.tiempo_candidata = ahora
            self.historial.clear()
            return None

        self.historial.append((ahora, letra))

        if ahora - self.tiempo_candidata >= self.fijar_seg:
            if letra != self.ultima_letra_confirmada:
                self.ultima_letra_confirmada = letra
                self.historial.clear()
                return letra

        return None

    def reset(self):
        """Limpia el estado del adaptador entre niveles o partidas."""
        self.historial.clear()
        self.candidata = None
        self.tiempo_candidata = 0.0
        self.ultima_letra_confirmada = None