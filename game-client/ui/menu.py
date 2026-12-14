"""Menú principal: logo, personajes y las tres opciones con el micrófono como indicador."""
from __future__ import annotations

import pygame

from ui import grafico as g
from ui.base import Escena, ayuda, dibujar_calle

LOGO_ESQUINA = (436, 40)


class EscenaMenu(Escena):
    musica = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.opciones = g.ListaOpciones(
            [("Empezar", "empezar"), ("Diccionario", "diccionario"), ("Salir del juego", "salir")],
            centro_x=645, y=453, separacion=87, tam=60, audio=app.audio)
        self.cuenta = pygame.Rect(0, 0, 0, 0)
        self.cuenta_abajo = False

    def evento(self, e):
        if e.type == pygame.MOUSEMOTION:
            sobre_cuenta = self.cuenta.collidepoint(e.pos)
            self.app.cursor(self.opciones.evento(e) or sobre_cuenta)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.cuenta.collidepoint(e.pos):
            self.cuenta_abajo = True
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.cuenta_abajo:
            self.cuenta_abajo = False
            if self.cuenta.collidepoint(e.pos):
                self._ir_cuenta()
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_c:
            self._ir_cuenta()
        else:
            self.opciones.evento(e)

    def _ir_cuenta(self):
        from ui.sesion import EscenaSesion
        self.app.audio.efecto("aceptar")
        self.app.ir(EscenaSesion(self.app, despues="menu"))

    def actualizar(self, dt):
        accion = self.opciones.actualizar(dt)
        if accion == "empezar":
            if self.app.sesion or self.app.sin_cuenta:
                from ui.camara import EscenaCamara
                self.app.ir(EscenaCamara(self.app))
            else:
                from ui.sesion import EscenaSesion
                self.app.ir(EscenaSesion(self.app, despues="camara"))
        elif accion == "diccionario":
            from ui.diccionario import EscenaDiccionario
            self.app.ir(EscenaDiccionario(self.app, volver=self))
        elif accion == "salir":
            self.app.salir()

    def dibujar(self, s):
        beat = self.app.audio.beat
        dibujar_calle(s, self.app.arte, beat, self.app.arte.personajes_menu, 0.5 * g.pulso(beat, 0.25))
        logo = self.app.arte.logo
        centro = (LOGO_ESQUINA[0] + logo.get_width() / 2, LOGO_ESQUINA[1] + logo.get_height() / 2)
        g.dibujar(s, logo, centro, 1.0 + 0.022 * g.pulso(beat, 0.3))
        self.opciones.dibujar(s, beat)
        self._dibujar_cuenta(s)
        ayuda(s, "Flechas o ratón para elegir   ·   Enter para aceptar   ·   C: cuenta   ·   F11 pantalla completa")

    def _dibujar_cuenta(self, s):
        sesion = self.app.sesion
        if sesion:
            nombre = sesion.nombre if len(sesion.nombre) <= 18 else sesion.nombre[:17] + "…"
            texto, color = f"Jugando como {nombre}  ·  Cambiar", g.CIAN
        elif self.app.sin_cuenta:
            texto, color = "Jugando sin cuenta  ·  Iniciar sesión", g.GRIS
        else:
            texto, color = "Iniciar sesión", g.AMARILLO
        sup = g.rotulo(texto, 18, "suave", relleno=color, contorno=None, grosor=0)
        rect = sup.get_rect(topright=(g.ANCHO - 34, 22)).inflate(32, 16)
        sobre = rect.collidepoint(pygame.mouse.get_pos())
        self.cuenta = g.pastilla(s, texto, rect.center, 18, color=color, alfa=235 if sobre else 200,
                                 borde=color if sobre else None)
