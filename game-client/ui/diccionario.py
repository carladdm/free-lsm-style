"""Diccionario: el abecedario de LSM, dibujado como en el diseño (panel, tarjetas y teclas)."""
from __future__ import annotations

import json
import math

import pygame

from ui import grafico as g
from ui.base import Escena
from reglas_lsm import VOCALES

PANEL = pygame.Rect(102, 40, 1142, 664)
INSIGNIA = pygame.Rect(115, 55, 118, 80)
_FILAS = ("ABCDEF", "GHIJKL", "MNÑOPQ", "RSTUVW")
TARJETAS = [(letra, pygame.Rect(166 + 171 * c, 153 + 119 * f, 158, 105))
            for f, letras in enumerate(_FILAS) for c, letra in enumerate(letras)]
TARJETAS += [(letra, pygame.Rect(422 + 171 * c, 630, 158, 106)) for c, letra in enumerate("XYZ")]
CON_MOVIMIENTO = set("JKÑQXZ")
NIVEL_2 = set("MPLST")
COMO_SE_HACE = {
    "A": "Puño cerrado con el pulgar al costado del índice.",
    "E": "Dedos doblados con las puntas apoyadas sobre el pulgar.",
    "I": "Puño cerrado con el meñique estirado hacia arriba.",
    "O": "Junta las puntas de los dedos con el pulgar formando un círculo.",
    "U": "Índice y medio estirados hacia arriba, juntos.",
    "M": "Índice, medio y anular estirados apuntando hacia abajo.",
    "P": "Índice y medio separados, con el pulgar entre ellos.",
    "L": "Índice hacia arriba y el pulgar abierto hacia un lado.",
    "S": "Puño cerrado con el pulgar cruzado al frente de los dedos.",
    "T": "Puño con la punta del pulgar entre el índice y el medio.",
}
DIRECCIONES = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1),
               pygame.K_a: (-1, 0), pygame.K_d: (1, 0), pygame.K_w: (0, -1), pygame.K_s: (0, 1)}
TECLA_MENU = pygame.Rect(160, 640, 220, 38)
TECLA_VOLVER = pygame.Rect(1044, 640, 150, 38)


class EscenaDiccionario(Escena):
    def __init__(self, app, volver):
        super().__init__(app)
        self.volver = volver
        self.seleccion: int | None = None
        self.abajo: int | None = None
        self.boton_abajo: str | None = None
        self.ampliada: int | None = None
        self.t_ampliada = 0.0
        self.t = 0.0
        with open(g.ruta("arte", "manos", "posiciones.json"), encoding="utf-8") as f:
            self.posiciones = json.load(f)
        self.manos = {letra: g.imagen("arte", "manos", f"{'NN' if letra == 'Ñ' else letra}.png")
                      for letra, _ in TARJETAS}
        self.fondo = self._fondo()

    def _fondo(self) -> pygame.Surface:
        """Ladrillos + panel + títulos: lo que no cambia se dibuja una sola vez."""
        sup = g.imagen("arte", "fondo_diccionario.png").copy()
        sup.blit(g.panel(PANEL.w, PANEL.h), PANEL)
        # línea del subtítulo de lado a lado
        pygame.draw.line(sup, (150, 166, 180), (PANEL.left + 140, 125), (PANEL.right - 24, 125), 2)
        pygame.draw.line(sup, (52, 62, 82), (PANEL.left + 140, 128), (PANEL.right - 24, 128), 2)
        subtitulo = g.rotulo("LENGUA DE SEÑAS MEXICANA", 20, "pixel", relleno=g.CIAN, contorno=g.MARINO, grosor=3)
        caja = subtitulo.get_rect(center=(672, 126)).inflate(16, -6)
        pygame.draw.rect(sup, (64, 76, 96), caja, border_radius=4)
        pygame.draw.rect(sup, (40, 46, 66), caja, 2, border_radius=4)
        sup.blit(subtitulo, subtitulo.get_rect(center=(672, 126)))
        # insignia con el logo
        sup.blit(g.placa(INSIGNIA.w, INSIGNIA.h, colgante=False), INSIGNIA)
        logo = self.app.arte.logo
        chico = pygame.transform.smoothscale(logo, (96, round(96 * logo.get_height() / logo.get_width())))
        sup.blit(chico, chico.get_rect(center=INSIGNIA.center).move(0, -2))
        # título con manchas de pintura rosa
        for x, y, r in ((392, 30, 9), (374, 48, 5), (952, 34, 10), (968, 56, 6), (938, 18, 4)):
            pygame.draw.circle(sup, (236, 60, 132), (x, y), r)
        g.dibujar(sup, g.rotulo("DICCIONARIO", 84, relleno=(g.AMARILLO, g.NARANJA, (255, 86, 60)), grosor=6,
                                brillo=g.ROSA, radio_brillo=14, sombra=4), (672, 66))
        # ayudas de teclado y pie
        self._tecla(sup, TECLA_MENU, "B", "VOLVER AL MENÚ")
        self._tecla(sup, TECLA_VOLVER, "ESC", "VOLVER")
        g.dibujar(sup, g.rotulo("ABECEDARIO LSM • BARS & SINGS", 12, "pixel", relleno=(216, 221, 227), grosor=2),
                  (1230, 745), ancla="midright")       # debajo de las tarjetas X, Y, Z
        return sup

    @staticmethod
    def _tecla(sup, rect, tecla, texto):
        cap = g.tecla(tecla, 12)
        sup.blit(cap, cap.get_rect(midleft=(rect.left + 6, rect.centery)))
        g.dibujar(sup, g.rotulo(texto, 14, "pixel", relleno=(226, 232, 238), grosor=2),
                  (rect.left + cap.get_width() + 16, rect.centery + 1), ancla="midleft")

    # ---- eventos -------------------------------------------------------------
    def evento(self, e):
        if self.ampliada is not None:
            if e.type == pygame.MOUSEBUTTONUP or (e.type == pygame.KEYDOWN and e.key in (
                    pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_BACKSPACE)):
                self.ampliada = None
                self.app.audio.efecto("volver", 0.7)
            return
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self._ir(self.volver)
            elif e.key == pygame.K_b:
                from ui.menu import EscenaMenu
                self.app.motor.apagar_camara()
                self._ir(EscenaMenu(self.app))
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) and self.seleccion is not None:
                self._ampliar(self.seleccion)
            elif e.key in DIRECCIONES:
                self._mover(*DIRECCIONES[e.key])
        elif e.type == pygame.MOUSEMOTION:
            sobre = self._tarjeta_en(e.pos)
            if sobre is not None and sobre != self.seleccion:
                self.seleccion = sobre
                self.app.audio.efecto("mover", 0.5)
            self.app.cursor(sobre is not None or TECLA_MENU.collidepoint(e.pos) or TECLA_VOLVER.collidepoint(e.pos))
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.abajo = self._tarjeta_en(e.pos)
            self.boton_abajo = ("menu" if TECLA_MENU.collidepoint(e.pos) else
                                "volver" if TECLA_VOLVER.collidepoint(e.pos) else None)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            abajo, self.abajo = self.abajo, None
            boton, self.boton_abajo = self.boton_abajo, None
            if abajo is not None and self._tarjeta_en(e.pos) == abajo:
                self._ampliar(abajo)
            elif boton == "volver" and TECLA_VOLVER.collidepoint(e.pos):
                self._ir(self.volver)
            elif boton == "menu" and TECLA_MENU.collidepoint(e.pos):
                from ui.menu import EscenaMenu
                self.app.motor.apagar_camara()
                self._ir(EscenaMenu(self.app))

    def _ir(self, escena):
        self.app.audio.efecto("volver", 0.7)
        self.app.cursor(False)
        self.app.ir(escena)

    def _ampliar(self, i: int):
        self.ampliada = i
        self.t_ampliada = self.t
        self.app.audio.efecto("aceptar", 0.7)

    @staticmethod
    def _tarjeta_en(pos) -> int | None:
        for i, (_, rect) in enumerate(TARJETAS):
            if rect.collidepoint(pos):
                return i
        return None

    def _mover(self, dx: int, dy: int):
        if self.seleccion is None:
            self.seleccion = 0
            return
        origen = pygame.Vector2(TARJETAS[self.seleccion][1].center)
        mejor, costo_mejor = self.seleccion, math.inf
        for i, (_, rect) in enumerate(TARJETAS):
            d = pygame.Vector2(rect.center) - origen
            avance = d.x * dx + d.y * dy
            if avance <= 0:
                continue
            costo = avance + 3 * abs(d.x * dy + d.y * dx)
            if costo < costo_mejor:
                mejor, costo_mejor = i, costo
        if mejor != self.seleccion:
            self.app.audio.efecto("mover", 0.5)
        self.seleccion = mejor

    def actualizar(self, dt):
        self.t += dt

    # ---- dibujo --------------------------------------------------------------
    def _dibujar_tarjeta(self, s, i: int, escala: float = 1.0, centro=None, resaltada=False):
        letra, rect = TARJETAS[i]
        w, h = round(rect.w * escala), round(rect.h * escala)
        cuerpo = g.tarjeta(rect.w, rect.h, resaltada)
        capa = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        capa.blit(cuerpo, (0, 0))
        mano = self.manos[letra]
        ox, oy = self.posiciones[letra]
        capa.blit(mano, (ox, oy))
        g.dibujar(capa, g.rotulo(letra, 22, "pixel", relleno=(44, 40, 70), contorno=None, grosor=0),
                  (rect.w - 12, rect.h - 11), ancla="bottomright")
        if escala != 1.0:
            capa = pygame.transform.scale(capa, (w, h)) if escala >= 2 else pygame.transform.smoothscale(capa, (w, h))
        destino = capa.get_rect(center=centro or rect.center)
        s.blit(capa, destino)
        return destino

    def dibujar(self, s):
        s.blit(self.fondo, (0, 0))
        raton = pygame.mouse.get_pos()
        for boton, rect in (("menu", TECLA_MENU), ("volver", TECLA_VOLVER)):
            if rect.collidepoint(raton) and self.ampliada is None:
                g.dibujar(s, _capa_resalte(rect.size), rect.center, 0.96 if self.boton_abajo == boton else 1.0)
        for i in range(len(TARJETAS)):
            if i == self.seleccion and self.ampliada is None:
                continue
            self._dibujar_tarjeta(s, i)
        if self.seleccion is not None and self.ampliada is None:
            escala = 0.96 if self.abajo == self.seleccion else 1.05
            r = self._dibujar_tarjeta(s, self.seleccion, escala, resaltada=True)
            pygame.draw.rect(s, g.MARINO, r.inflate(10, 10), 3, border_radius=10)
            pygame.draw.rect(s, g.AMARILLO, r.inflate(6, 6), 4, border_radius=9)
        if self.ampliada is not None:
            self._dibujar_ampliada(s)

    def _dibujar_ampliada(self, s):
        g.velo(s, 200)
        letra, rect = TARJETAS[self.ampliada]
        aparicion = g.salida_suave((self.t - self.t_ampliada) / 0.16)
        r = self._dibujar_tarjeta(s, self.ampliada, 2.6 * (0.9 + 0.1 * aparicion), centro=(672, 290), resaltada=True)
        pygame.draw.rect(s, g.AMARILLO, r.inflate(10, 10), 5, border_radius=14)
        lineas = [COMO_SE_HACE.get(letra, "Imita la mano de la ilustración.")]
        if letra in CON_MOVIMIENTO:
            lineas.append("Esta letra lleva movimiento: sigue la flecha roja.")
        if letra in VOCALES:
            lineas.append("Sale en el nivel 1 (vocales).")
        elif letra in NIVEL_2:
            lineas.append("Sale en el nivel 2 (sílabas).")
        caja = pygame.Rect(0, 0, 820, 40 + 36 * len(lineas))
        caja.midtop = (672, r.bottom + 26)
        s.blit(g.panel(caja.w, caja.h), caja)
        for k, linea in enumerate(lineas):
            g.dibujar(s, g.rotulo(linea, 24, "suave", relleno=g.BLANCO if k == 0 else g.CIAN, grosor=3),
                      (672, caja.top + 38 + 36 * k))
        g.pastilla(s, "Clic, Enter o Esc para cerrar", (672, 734), 15, color=g.GRIS, alfa=180, relleno=(16, 5))


def _capa_resalte(tam) -> pygame.Surface:
    sup = pygame.Surface(tam, pygame.SRCALPHA)
    pygame.draw.rect(sup, (255, 255, 255, 40), sup.get_rect(), border_radius=8)
    return sup
