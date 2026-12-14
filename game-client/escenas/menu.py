"""Menú principal: logo, personajes y las tres opciones con el micrófono como indicador."""
from __future__ import annotations

import pygame

import grafico as g
from escenas.base import Escena, ayuda, dibujar_calle

LOGO_ESQUINA = (436, 40)


class EscenaMenu(Escena):
    musica = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.opciones = g.ListaOpciones(
            [("Empezar", "empezar"), ("Diccionario", "diccionario"), ("Salir del juego", "salir")],
            centro_x=645, y=453, separacion=87, tam=60, audio=app.audio)

    def evento(self, e):
        if e.type == pygame.MOUSEMOTION:
            self.app.cursor(self.opciones.evento(e))
        else:
            self.opciones.evento(e)

    def actualizar(self, dt):
        accion = self.opciones.actualizar(dt)
        if accion == "empezar":
            from escenas.camara import EscenaCamara
            self.app.ir(EscenaCamara(self.app))
        elif accion == "diccionario":
            from escenas.diccionario import EscenaDiccionario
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
        ayuda(s, "Flechas o ratón para elegir   ·   Enter para aceptar   ·   F11 pantalla completa")
