"""Elegir con qué cámara jugar, con vista previa en vivo de cada una."""
from __future__ import annotations

import math

import pygame

import grafico as g
from escenas.base import Escena, ayuda, dibujar_calle
from motor import BuscadorCamaras, MotorLSM

PROPORCION = 16 / 9


class EscenaCamara(Escena):
    musica = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.buscador: BuscadorCamaras | None = None
        self.seleccion = 0
        self.t = 0.0
        self.presion: float | None = None       # animación de "presionar" antes de empezar
        self.boton_jugar = pygame.Rect(0, 0, 300, 66)
        self.boton_jugar.center = (672, 652)
        self.raton_en_boton = False
        self.boton_abajo = False
        self.ultimo_clic = -1.0
        self._ultimas_vistas = []
        self._preferida_aplicada = app.indice_camara is None

    # ---- ciclo -------------------------------------------------------------
    def entrar(self):
        super().entrar()
        self.app.motor.apagar_camara()          # la cámara del juego se suelta para la vista previa

    def salir(self):
        if self.buscador:
            self.buscador.cerrar()
            self.buscador = None

    def _buscar(self):
        if self.buscador:
            self.buscador.cerrar()
        self.buscador = BuscadorCamaras(proporcion=PROPORCION, ancho_vista=400)
        self.buscador.start()

    @property
    def vistas(self):
        if self.buscador:
            self._ultimas_vistas = self.buscador.vistas
            return self._ultimas_vistas
        return self._ultimas_vistas if self.presion is not None or self.app.motor.camara != MotorLSM.APAGADA else []

    # ---- eventos -------------------------------------------------------------
    def evento(self, e):
        if self.presion is not None:
            return
        vistas = self.vistas
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.app.audio.efecto("volver")
                from escenas.menu import EscenaMenu
                self.app.ir(EscenaMenu(self.app))
            elif e.key in (pygame.K_LEFT, pygame.K_a) and vistas:
                self._elegir((self.seleccion - 1) % len(vistas))
            elif e.key in (pygame.K_RIGHT, pygame.K_d) and vistas:
                self._elegir((self.seleccion + 1) % len(vistas))
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) and vistas:
                self._confirmar()
            elif e.key == pygame.K_r and self.buscador and not self.buscador.buscando:
                self.seleccion = 0
                self._buscar()
        elif e.type == pygame.MOUSEMOTION:
            sobre_tarjeta = self._tarjeta_en(e.pos)
            if sobre_tarjeta is not None:
                self._elegir(sobre_tarjeta)
            self.raton_en_boton = bool(vistas) and self.boton_jugar.collidepoint(e.pos)
            self.app.cursor(sobre_tarjeta is not None or self.raton_en_boton)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.boton_abajo = bool(vistas) and self.boton_jugar.collidepoint(e.pos)
            sobre_tarjeta = self._tarjeta_en(e.pos)
            if sobre_tarjeta is not None:
                doble_clic = sobre_tarjeta == self.seleccion and self.t - self.ultimo_clic < 0.4
                self.ultimo_clic = self.t
                self._elegir(sobre_tarjeta)
                if doble_clic:
                    self._confirmar()
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if self.boton_abajo and self.boton_jugar.collidepoint(e.pos):
                self._confirmar()
            self.boton_abajo = False

    def _elegir(self, i: int):
        self._preferida_aplicada = True
        if i != self.seleccion:
            self.app.audio.efecto("mover", 0.7)
        self.seleccion = i

    def _confirmar(self):
        if self.presion is None:
            self.presion = 0.0
            self.app.audio.efecto("aceptar")

    # ---- lógica --------------------------------------------------------------
    def actualizar(self, dt):
        self.t += dt
        if self.buscador is None and self.app.motor.camara == MotorLSM.APAGADA:
            self._buscar()
        vistas = self.vistas
        if vistas:
            self.seleccion = min(self.seleccion, len(vistas) - 1)
            if not self._preferida_aplicada:       # la cámara de la vez pasada, solo una vez
                for i, v in enumerate(vistas):
                    if v.indice == self.app.indice_camara:
                        self.seleccion = i
                        self._preferida_aplicada = True
        if self.presion is not None:
            self.presion += dt
            if self.presion >= 0.16:
                indice = vistas[self.seleccion].indice
                self.buscador.cerrar()
                self.buscador = None
                self.app.indice_camara = indice
                self.app.motor.usar_camara(indice)
                from escenas.partida import EscenaPartida
                self.app.ir(EscenaPartida(self.app, 0))
                self.presion = None

    def _geometria(self, n: int) -> list[pygame.Rect]:
        """Rectángulos de las vistas previas según cuántas cámaras haya."""
        if n <= 0:
            return []
        ancho = 400 if n <= 2 else 300
        alto = int(ancho / PROPORCION)
        separacion = ancho + 80
        x0 = 672 - separacion * (n - 1) / 2
        return [pygame.Rect(0, 0, ancho, alto).move(round(x0 + i * separacion - ancho / 2), 250)
                for i in range(n)]

    def _tarjeta_en(self, pos) -> int | None:
        for i, r in enumerate(self._geometria(len(self.vistas))):
            if r.inflate(40, 90).collidepoint(pos):
                return i
        return None

    # ---- dibujo --------------------------------------------------------------
    def dibujar(self, s):
        beat = self.app.audio.beat
        dibujar_calle(s, self.app.arte, beat, self.app.arte.personajes_menu)
        g.velo(s, 165)
        g.dibujar(s, g.rotulo("Elige tu cámara", 66, relleno=g.GRAFITI, grosor=5, brillo=g.CIAN,
                              radio_brillo=12, sombra=4), (672, 92))
        g.dibujar(s, g.rotulo("Escoge con qué cámara vas a jugar. Así te verás en el escenario.", 24,
                              "suave", contorno=g.MARINO, grosor=3), (672, 156))

        vistas = self.vistas
        if not vistas:
            self._dibujar_sin_camaras(s)
        golpe = g.pulso(beat, 0.35)
        for i, (vista, rect) in enumerate(zip(vistas, self._geometria(len(vistas)))):
            elegida = i == self.seleccion
            if elegida:
                halo = g.resplandor(max(rect.w, rect.h) // 2 + 60, (60, 200, 255), 90)
                s.blit(pygame.transform.smoothscale(halo, (rect.w + 140, rect.h + 140)),
                       rect.inflate(140, 140), special_flags=pygame.BLEND_ADD)
            pygame.draw.rect(s, (10, 8, 20), rect)
            if vista.imagen is not None:
                alto, ancho = vista.imagen.shape[:2]
                cruda = pygame.image.frombuffer(vista.imagen.tobytes(), (ancho, alto), "RGB")
                s.blit(pygame.transform.smoothscale(cruda, rect.size), rect)
            marco = g.marco(rect.w + 36, rect.h + 36, 18)
            caja_marco = marco.get_rect(center=rect.center)
            s.blit(marco, caja_marco)
            if elegida:
                pygame.draw.rect(s, g.MARINO, caja_marco.inflate(14, 14), 4, border_radius=14)
                pygame.draw.rect(s, g.AMARILLO, caja_marco.inflate(8, 8), 5, border_radius=12)
            etiqueta = f"Cámara {i + 1}"
            y = rect.bottom + 58
            if elegida:
                sup = g.rotulo(etiqueta, 40, relleno=g.GRAFITI, grosor=4, brillo=g.CIAN, radio_brillo=10, sombra=3)
                r = g.dibujar(s, sup, (rect.centerx + 22, y), 1.0 + 0.03 * golpe)
                mic = g.microfono()
                g.dibujar(s, mic, (r.left - mic.get_width() / 2 + 26, y - 5 * golpe))
            else:
                g.dibujar(s, g.rotulo(etiqueta, 40, relleno=g.BLANCO, grosor=4, sombra=3), (rect.centerx, y), alfa=200)

        if vistas:
            escala = 0.96 if (self.boton_abajo or self.presion is not None) else (1.04 if self.raton_en_boton else 1.0)
            placa = g.placa(self.boton_jugar.w, self.boton_jugar.h, colgante=False)
            g.dibujar(s, placa, self.boton_jugar.center, escala)
            g.dibujar(s, g.rotulo("¡A jugar!", 38, relleno=g.GRAFITI, grosor=4, sombra=2), self.boton_jugar.center, escala)
            ayuda(s, "Flechas o ratón para cambiar de cámara   ·   Enter jugar   ·   Esc volver")
        else:
            ayuda(s, "Esc volver")

    def _dibujar_sin_camaras(self, s):
        if self.buscador is None or self.buscador.buscando:
            for k in range(8):
                ang = self.t * 5 + k * math.pi / 4
                alfa = int(255 * ((k + 1) / 8))
                punto = pygame.Surface((14, 14), pygame.SRCALPHA)
                pygame.draw.circle(punto, (*g.CIAN, alfa), (7, 7), 6)
                s.blit(punto, (672 + 34 * math.cos(ang) - 7, 380 + 34 * math.sin(ang) - 7))
            g.dibujar(s, g.rotulo("Buscando cámaras…", 30, "suave", grosor=3), (672, 460))
            return
        g.dibujar(s, g.rotulo("No encontré ninguna cámara", 44, relleno=g.BLANCO, grosor=4, sombra=3), (672, 360))
        g.dibujar(s, g.rotulo("Conecta una cámara y presiona R para buscar otra vez.", 24, "suave", grosor=3),
                  (672, 425))
