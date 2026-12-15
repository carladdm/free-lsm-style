"""Resultados de un nivel: calificación, estadísticas y qué hacer después."""
from __future__ import annotations

import math

import pygame

from ui import grafico as g
from api_client import Tarea
from ui.base import Escena, ayuda, dibujar_calle
from lsm_adapter import NIVELES, Cancion

COLORES_CALIFICACION = {
    "S": (g.GRAFITI_FRIO, g.CIAN), "A": (g.GRAFITI, g.AMARILLO), "B": (g.GRAFITI_ACIERTO, g.VERDE),
    "C": (g.GRAFITI, g.NARANJA), "D": (g.GRAFITI_APAGADO, g.MARINO),
}
CENTRO_PANEL = (672, 420)


class EscenaResultados(Escena):
    musica = "menu"

    def __init__(self, app, cancion: Cancion, nivel_idx: int, puntaje_previo: int, duracion_s: float = 0.0):
        super().__init__(app)
        self.duracion_s = duracion_s
        self.envio: Tarea | None = None
        self.cancion = cancion
        self.nivel_idx = nivel_idx
        self.puntaje_previo = puntaje_previo
        self.total = puntaje_previo + cancion.puntaje
        self.ultimo = nivel_idx == len(NIVELES) - 1
        opciones = ([("Jugar otra vez", "otra"), ("Menú principal", "menu")] if self.ultimo else
                    [("Siguiente nivel", "siguiente"), ("Repetir nivel", "repetir"), ("Menú principal", "menu")])
        self.lista = g.ListaOpciones(opciones, centro_x=672, y=524, separacion=54, tam=40, audio=app.audio)
        self.t = 0.0
        self.ultimo_tic = 0.0
        self.calificacion_sonada = False

    def entrar(self):
        super().entrar()
        if self.envio is None:
            self._enviar()

    def _enviar(self):
        """POST /scores con la puntuación de este nivel (solo si hay sesión)."""
        if self.app.sesion is None:
            return
        self.envio = Tarea(self.app.api.enviar_puntuacion, self.app.sesion, self.cancion.nivel.numero,
                           self.cancion.puntaje, self.cancion.combo_maximo, self.duracion_s)

    def _puede_reintentar(self) -> bool:
        return (self.envio is not None and self.envio.lista and self.envio.error is not None
                and not self.envio.error.sesion_vencida)

    def evento(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_r and self._puede_reintentar():
            self.app.audio.efecto("aceptar", 0.7)
            self._enviar()
            return
        if e.type == pygame.MOUSEMOTION:
            self.app.cursor(self.lista.evento(e))
        else:
            self.lista.evento(e)

    def actualizar(self, dt):
        self.t += dt
        if self.envio is not None and self.envio.lista and self.envio.error and self.envio.error.sesion_vencida:
            self.app.sesion = None          # el JWT ya no sirve: se pedirá de nuevo al empezar
        if 0.3 < self.t < 1.5 and self.t - self.ultimo_tic > 0.07:
            self.ultimo_tic = self.t
            self.app.audio.efecto("click", 0.25)
        if self.t > 1.6 and not self.calificacion_sonada:
            self.calificacion_sonada = True
            self.app.audio.efecto("bocina" if self.cancion.calificacion in "SA" else "bien", 0.7)
        accion = self.lista.actualizar(dt)
        if not accion:
            return
        from ui.partida import EscenaPartida
        if accion == "siguiente":
            self.app.ir(EscenaPartida(self.app, self.nivel_idx + 1, self.total))
        elif accion == "repetir":
            self.app.ir(EscenaPartida(self.app, self.nivel_idx, self.puntaje_previo))
        elif accion == "otra":
            self.app.ir(EscenaPartida(self.app, 0, 0))
        elif accion == "menu":
            from ui.menu import EscenaMenu
            self.app.motor.apagar_camara()
            self.app.ir(EscenaMenu(self.app))

    def dibujar(self, s):
        beat = self.app.audio.beat
        dibujar_calle(s, self.app.arte, beat, self.app.arte.personajes_menu)
        g.velo(s, 150)
        titulo = "¡Show terminado!" if self.ultimo else f"¡Nivel {self.cancion.nivel.numero} completado!"
        g.dibujar(s, g.rotulo(titulo, 64, relleno=g.GRAFITI, grosor=5, brillo=g.CIAN, radio_brillo=12, sombra=4),
                  (672, 82), g.rebote(self.t / 0.45))
        panel = g.panel(620, 530)
        s.blit(panel, panel.get_rect(center=CENTRO_PANEL))

        letra = self.cancion.calificacion
        relleno, brillo = COLORES_CALIFICACION[letra]
        escala = g.rebote((self.t - 1.3) / 0.4) if self.t > 1.3 else 0.0
        if escala > 0:
            g.dibujar(s, g.rotulo(letra, 150, relleno=relleno, grosor=7, brillo=brillo, radio_brillo=18, sombra=6),
                      (500, 310), escala * (1 + 0.04 * g.pulso(beat, 0.3)))
        g.dibujar(s, g.rotulo("Calificación", 22, "suave", relleno=g.GRIS, grosor=3), (500, 412))

        conteo = self.cancion.conteo()
        avance = g.salida_suave((self.t - 0.3) / 1.2)
        filas = [
            ("Puntos del nivel", f"{round(self.cancion.puntaje * avance):04d}"),
            ("Perfectos", str(conteo["perfecto"])),
            ("Bien", str(conteo["bien"])),
            ("Fallos", str(conteo["fallo"])),
            ("Combo máximo", str(self.cancion.combo_maximo)),
            ("Precisión", f"{round(100 * self.cancion.precision)}%"),
            ("Total", f"{round(self.puntaje_previo + self.cancion.puntaje * avance):04d}"),
        ]
        for k, (nombre, valor) in enumerate(filas):
            y = 196 + 38 * k
            color = g.AMARILLO if nombre == "Total" else g.BLANCO
            g.dibujar(s, g.rotulo(nombre, 24, "suave", relleno=g.GRIS if nombre != "Total" else g.AMARILLO, grosor=3),
                      (612, y), ancla="midleft")
            g.dibujar(s, g.rotulo(valor, 18, "pixel", relleno=color, grosor=3), (944, y), ancla="midright")
        self._dibujar_envio(s)
        pygame.draw.line(s, (67, 78, 98), (390, 478), (954, 478), 3)
        self.lista.dibujar(s, beat)
        ayuda(s, "Flechas o ratón para elegir   ·   Enter aceptar")

    def _dibujar_envio(self, s):
        """Estado del envío al ranking, debajo de las estadísticas."""
        y = 456
        if self.envio is None:
            texto, color = "Inicia sesión desde el menú para guardar tu puntuación en el ranking.", g.GRIS
        elif not self.envio.lista:
            for k in range(8):
                ang = self.t * 6 + k * math.pi / 4
                pygame.draw.circle(s, g.CIAN, (430 + 11 * math.cos(ang), y + 11 * math.sin(ang)), 1 + k // 3)
            texto, color = "Guardando tu puntuación en el ranking…", g.BLANCO
        elif self.envio.error is None:
            texto, color = "¡Puntuación guardada en el ranking!", g.VERDE
        else:
            texto = self.envio.error.mensaje
            if self._puede_reintentar():
                texto += "  R: reintentar"
            color = (255, 170, 180)
        g.dibujar(s, g.rotulo(texto, 19, "suave", relleno=color, grosor=3), (672, y))
