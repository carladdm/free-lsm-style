"""
Iniciar sesión con la cuenta de la web, para que la puntuación llegue al ranking.

Según el contrato de la API, el juego hace su propio login (/auth/login) y guarda el JWT solo en
memoria. También se puede jugar sin cuenta: el juego funciona igual, pero no guarda puntos.
"""
from __future__ import annotations

import math

import pygame

from ui import grafico as g
from api_client import Tarea
from ui.base import Escena, ayuda, dibujar_calle

PANEL = pygame.Rect(0, 0, 760, 410)
PANEL.center = (672, 420)
CAMPO_X, CAMPO_ANCHO, CAMPO_ALTO = 392, 560, 54
BOTON_ENTRAR = pygame.Rect(392, 548, 270, 60)
BOTON_SIN_CUENTA = pygame.Rect(682, 548, 270, 60)


class Campo:
    def __init__(self, etiqueta: str, y: int, ejemplo: str, secreto: bool = False, maximo: int = 254):
        self.etiqueta = etiqueta
        self.rect = pygame.Rect(CAMPO_X, y, CAMPO_ANCHO, CAMPO_ALTO)
        self.ejemplo = ejemplo
        self.secreto = secreto
        self.maximo = maximo
        self.texto = ""

    def escribir(self, texto: str):
        limpio = "".join(c for c in texto if c.isprintable() and c not in "\r\n\t")
        self.texto = (self.texto + limpio)[:self.maximo]


class EscenaSesion(Escena):
    musica = "menu"

    def __init__(self, app, despues: str = "camara"):
        super().__init__(app)
        self.despues = despues                    # "camara" (venía de Empezar) o "menu"
        self.campos = [Campo("Correo", 290, "tu@correo.com"),
                       Campo("Contraseña", 388, "la de tu cuenta", secreto=True, maximo=72)]
        self.campos[0].texto = app.ultimo_email
        self.botones = [("Entrar", "entrar", BOTON_ENTRAR), ("Jugar sin cuenta", "sin_cuenta", BOTON_SIN_CUENTA)]
        self.foco = 1 if app.ultimo_email else 0  # 0-1 campos, 2-3 botones
        self.tarea: Tarea | None = None
        self.mensaje: tuple[str, tuple] | None = None
        self.abajo: str | None = None
        self.t = 0.0
        self.mic = list(self._lugar_mic(self.foco))

    # ---- ciclo -------------------------------------------------------------
    def entrar(self):
        super().entrar()
        pygame.key.start_text_input()
        if self.app.servidor_en_linea is not True:
            self.app.revisar_servidor()

    def salir(self):
        pygame.key.stop_text_input()

    @property
    def ocupada(self) -> bool:
        return self.tarea is not None and not self.tarea.lista

    # ---- eventos -------------------------------------------------------------
    def evento(self, e):
        if self.ocupada:
            return
        if e.type == pygame.TEXTINPUT and self.foco < 2:
            self.campos[self.foco].escribir(e.text)
            self.mensaje = None
        elif e.type == pygame.KEYDOWN:
            self._tecla(e)
        elif e.type == pygame.MOUSEMOTION:
            sobre = self._elemento_en(e.pos)
            self.app.cursor(sobre is not None)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            sobre = self._elemento_en(e.pos)
            if sobre is not None:
                self._enfocar(sobre)
                if sobre >= 2:
                    self.abajo = self.botones[sobre - 2][1]
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            abajo, self.abajo = self.abajo, None
            sobre = self._elemento_en(e.pos)
            if abajo and sobre is not None and sobre >= 2 and self.botones[sobre - 2][1] == abajo:
                self._accion(abajo)

    def _tecla(self, e):
        if e.key == pygame.K_ESCAPE:
            self.app.audio.efecto("volver")
            self._ir_menu()
        elif e.key == pygame.K_TAB:
            paso = -1 if e.mod & pygame.KMOD_SHIFT else 1
            self._enfocar((self.foco + paso) % 4)
        elif e.key == pygame.K_DOWN:
            self._enfocar(min(3, self.foco + 1))
        elif e.key == pygame.K_UP:
            self._enfocar(max(0, self.foco - 1 if self.foco != 3 else 1))
        elif e.key in (pygame.K_LEFT, pygame.K_RIGHT) and self.foco >= 2:
            self._enfocar(5 - self.foco)
        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.foco == 0:
                self._enfocar(1)
            elif self.foco in (1, 2):
                self._accion("entrar")
            else:
                self._accion("sin_cuenta")
        elif e.key == pygame.K_BACKSPACE and self.foco < 2:
            campo = self.campos[self.foco]
            campo.texto = "" if e.mod & pygame.KMOD_CTRL else campo.texto[:-1]
        elif e.key == pygame.K_v and e.mod & pygame.KMOD_CTRL and self.foco < 2:
            self.campos[self.foco].escribir(_portapapeles())

    def _enfocar(self, i: int):
        if i != self.foco:
            self.app.audio.efecto("mover", 0.6)
        self.foco = i

    def _elemento_en(self, pos) -> int | None:
        for i, campo in enumerate(self.campos):
            if campo.rect.collidepoint(pos):
                return i
        for i, (_, _, rect) in enumerate(self.botones):
            if rect.collidepoint(pos):
                return i + 2
        return None

    def _accion(self, accion: str):
        if accion == "sin_cuenta":
            self.app.audio.efecto("aceptar")
            self.app.sesion = None
            self.app.sin_cuenta = True
            self._seguir()
            return
        correo, contrasena = (c.texto for c in self.campos)
        if "@" not in correo:
            self._error("Escribe el correo con el que te registraste en la web.", foco=0)
        elif not contrasena:
            self._error("Escribe tu contraseña.", foco=1)
        else:
            self.app.audio.efecto("aceptar")
            self.mensaje = None
            self.tarea = Tarea(self.app.api.iniciar_sesion, correo, contrasena)

    def _error(self, texto: str, foco: int | None = None):
        self.mensaje = (texto, g.ROJO)
        self.app.audio.efecto("error", 0.6)
        if foco is not None:
            self.foco = foco

    def _seguir(self):
        if self.despues == "camara":
            from ui.camara import EscenaCamara
            self.app.ir(EscenaCamara(self.app))
        else:
            self._ir_menu()

    def _ir_menu(self):
        from ui.menu import EscenaMenu
        self.app.ir(EscenaMenu(self.app))

    # ---- lógica --------------------------------------------------------------
    def actualizar(self, dt):
        self.t += dt
        x, y = self._lugar_mic(self.foco)
        self.mic[0] = g.acercar(self.mic[0], x, dt, 18)
        self.mic[1] = g.acercar(self.mic[1], y, dt, 18)
        if self.tarea is None or not self.tarea.lista:
            return
        tarea, self.tarea = self.tarea, None
        if tarea.error:
            self._error(tarea.error.mensaje, foco=1 if tarea.error.estado == 401 else None)
            if tarea.error.sin_conexion:
                self.app.revisar_servidor()
            return
        self.app.sesion = tarea.resultado
        self.app.sin_cuenta = False
        self.app.ultimo_email = tarea.resultado.email
        self.app.servidor_en_linea = True
        self.campos[1].texto = ""
        self._seguir()

    def _lugar_mic(self, foco: int) -> tuple[float, float]:
        rect = self.campos[foco].rect if foco < 2 else self.botones[foco - 2][2]
        return rect.left - 42, rect.centery

    # ---- dibujo --------------------------------------------------------------
    def dibujar(self, s):
        beat = self.app.audio.beat
        dibujar_calle(s, self.app.arte, beat, self.app.arte.personajes_menu)
        g.velo(s, 165)
        g.dibujar(s, g.rotulo("Inicia sesión", 66, relleno=g.GRAFITI, grosor=5, brillo=g.CIAN, radio_brillo=12,
                              sombra=4), (672, 92))
        g.dibujar(s, g.rotulo("Usa la cuenta que creaste en la web y tu puntuación entrará al ranking.", 23,
                              "suave", grosor=3), (672, 156))
        s.blit(g.panel(PANEL.w, PANEL.h), PANEL)
        self._dibujar_servidor(s)
        for i, campo in enumerate(self.campos):
            self._dibujar_campo(s, campo, i == self.foco)
        self._dibujar_mensaje(s)
        raton = pygame.mouse.get_pos()
        for i, (texto, accion, rect) in enumerate(self.botones):
            enfocado = self.foco == i + 2
            escala = 0.96 if self.abajo == accion else (1.03 if rect.collidepoint(raton) or enfocado else 1.0)
            g.dibujar(s, g.placa(rect.w, rect.h, colgante=False), rect.center, escala)
            relleno = g.GRAFITI if enfocado else (g.BLANCO if accion == "entrar" else g.GRIS)
            etiqueta = "Entrando…" if accion == "entrar" and self.ocupada else texto
            g.dibujar(s, g.rotulo(etiqueta, 30, relleno=relleno, grosor=4, sombra=2), rect.center, escala)
        mic = g.microfono(2)
        g.dibujar(s, mic, (self.mic[0], self.mic[1] - 4 * g.pulso(beat, 0.35)))
        ayuda(s, "Tab o flechas: cambiar   ·   Enter: entrar   ·   Esc: volver al menú")

    def _dibujar_servidor(self, s):
        estado = self.app.servidor_en_linea
        if estado is None:
            texto, color = "Buscando el servidor…", g.AMARILLO
        elif estado:
            texto, color = "Servidor en línea", g.VERDE
        else:
            texto, color = "Sin conexión con el servidor: puedes jugar sin cuenta", g.ROJO
        r = g.pastilla(s, texto, (672, PANEL.top + 40), 18, color=g.BLANCO, fondo=g.MARINO, relleno=(18, 6))
        pygame.draw.circle(s, color, (r.left - 12, r.centery), 7)

    def _dibujar_campo(self, s, campo: Campo, enfocado: bool):
        g.dibujar(s, g.rotulo(campo.etiqueta, 22, "suave", relleno=g.GRIS if not enfocado else g.AMARILLO, grosor=3),
                  (campo.rect.left + 2, campo.rect.top - 18), ancla="midleft")
        pygame.draw.rect(s, g.MARINO, campo.rect.inflate(6, 6), border_radius=12)
        pygame.draw.rect(s, (250, 252, 255) if enfocado else g.TARJETA, campo.rect, border_radius=10)
        if enfocado:
            pygame.draw.rect(s, g.AMARILLO, campo.rect.inflate(6, 6), 4, border_radius=12)
        interior = campo.rect.inflate(-28, 0)
        cursor_x = interior.left
        if not campo.texto and not enfocado:
            g.dibujar(s, g.rotulo(campo.ejemplo, 24, "suave", relleno=(140, 150, 166), contorno=None, grosor=0),
                      (interior.left, interior.centery), ancla="midleft")
        elif campo.secreto:
            for k in range(min(len(campo.texto), (interior.w - 10) // 22)):
                pygame.draw.circle(s, g.MARINO, (interior.left + 9 + 22 * k, interior.centery), 7)
            cursor_x = interior.left + 22 * min(len(campo.texto), (interior.w - 10) // 22)
        elif campo.texto:
            sup = g.fuente("suave", 26).render(campo.texto, True, g.MARINO)
            corte = max(0, sup.get_width() - interior.w + 6)      # si no cabe, se ve el final
            s.blit(sup, (interior.left, interior.centery - sup.get_height() // 2), area=pygame.Rect(corte, 0, interior.w, sup.get_height()))
            cursor_x = interior.left + sup.get_width() - corte
        if enfocado and not self.ocupada and math.sin(self.t * 7) > -0.2:
            pygame.draw.line(s, g.MARINO, (cursor_x + 2, interior.centery - 14), (cursor_x + 2, interior.centery + 14), 3)

    def _dibujar_mensaje(self, s):
        if self.ocupada:
            for k in range(8):
                ang = self.t * 6 + k * math.pi / 4
                pygame.draw.circle(s, g.CIAN, (520 + 14 * math.cos(ang), 498 + 14 * math.sin(ang)), 2 + k // 3)
            g.dibujar(s, g.rotulo("Revisando tu cuenta…", 22, "suave", grosor=3), (545, 498), ancla="midleft")
        elif self.mensaje:
            texto, color = self.mensaje
            g.dibujar(s, g.rotulo(texto, 21, "suave", relleno=(255, 214, 220) if color == g.ROJO else color, grosor=3),
                      (672, 498))


def _portapapeles() -> str:
    """Pegar con Ctrl+V (si el sistema lo permite)."""
    try:
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        datos = pygame.scrap.get(pygame.SCRAP_TEXT)
    except (pygame.error, AttributeError):
        return ""
    if not datos:
        return ""
    for codificacion in ("utf-8", "utf-16-le", "latin-1"):
        try:
            return datos.decode(codificacion).replace("\x00", "").strip()
        except UnicodeDecodeError:
            continue
    return ""
