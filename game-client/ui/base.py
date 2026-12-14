"""Piezas comunes a todas las pantallas."""
from __future__ import annotations

import pygame

from ui import grafico as g

FAROL = (905, 57)          # foco del poste de luz en el fondo


class Escena:
    musica: str | None = None      # pista que debe sonar en esta pantalla

    def __init__(self, app):
        self.app = app

    def entrar(self):
        if self.musica:
            self.app.audio.asegurar(self.musica)

    def salir(self):
        pass

    def evento(self, e: pygame.event.Event):
        pass

    def actualizar(self, dt: float):
        pass

    def dibujar(self, s: pygame.Surface):
        pass


def dibujar_calle(s: pygame.Surface, arte, beat: float, personajes, golpe: float = 0.0):
    """Callejón + luz del farol + personajes cabeceando al ritmo."""
    arte.fondo.dibujar(s, golpe)
    luz = g.resplandor(120, (255, 196, 120), 70 + 10 * round(6 * g.pulso(beat, 0.5)))
    s.blit(luz, luz.get_rect(center=FAROL), special_flags=pygame.BLEND_ADD)
    for p in personajes:
        p.dibujar(s, g.pulso(beat, 0.45))


def ayuda(s: pygame.Surface, texto: str, y: int = 734):
    g.pastilla(s, texto, (g.ANCHO // 2, y), 15, "suave", color=g.GRIS, alfa=180, relleno=(16, 5))
