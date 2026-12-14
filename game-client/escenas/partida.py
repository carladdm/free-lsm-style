"""
La partida: juego de ritmo con la cámara.

La fila de vocales o sílabas aparece en grafiti, el micrófono brinca sobre la que toca en
cada beat y el jugador hace la seña antes de que se acabe su turno. Entre más pronto, mejor.
"""
from __future__ import annotations

import math
import time

import pygame

import grafico as g
from escenas.base import Escena, ayuda, dibujar_calle
from motor import MotorLSM
from reglas_lsm import CONSONANTES, VOCALES, ArmadorSilabas, ConfirmadorLetra
from ritmo import BEATS_CUENTA, NIVELES, Cancion

FEED = pygame.Rect(454, 424, 436, 278)          # hueco blanco del diseño: aquí va la cámara
MARCO = FEED.inflate(40, 40)
PLACA_DICC = pygame.Rect(268, 0, 207, 56)
PLACA_PAUSA = pygame.Rect(815, 0, 207, 56)
FILA_Y = 292
PISTA_Y = 377
FRAMES_CONFIRMAR = 5          # se ajusta al empezar cada turno
ESPERA_VOCAL = 3.0

JUICIOS = {
    "perfecto": ("¡PERFECTO!", g.GRAFITI_FRIO, "perfecto"),
    "bien": ("¡BIEN!", g.GRAFITI_ACIERTO, "bien"),
    "fallo": ("¡FALLO!", ((255, 200, 200), g.ROJO, (170, 30, 60)), "fallo"),
}


class EscenaPartida(Escena):
    def __init__(self, app, nivel_idx: int, puntaje_previo: int = 0):
        super().__init__(app)
        self.nivel_idx = nivel_idx
        self.nivel = NIVELES[nivel_idx]
        self.puntaje_previo = puntaje_previo
        self.cancion = Cancion(self.nivel)
        self.confirmador = ConfirmadorLetra(FRAMES_CONFIRMAR, 1 if self.nivel.numero == 1 else 2,
                                            permitidas=self.nivel.letras)
        self.armador = ArmadorSilabas(ESPERA_VOCAL)
        self.estado = "preparando"
        self.t = 0.0
        self.t_listo: float | None = None
        self.t_fin = 0.0
        self.ultimo_cuadro = 0
        self.imagen_camara: pygame.Surface | None = None
        self.lectura = None
        self.popups: list[dict] = []
        self.aviso: tuple[str, tuple, float] | None = None
        self.sacudida = 0.0
        self.destello = 0.0
        self.pulso_puntaje = 0.0
        self.pulso_combo = 0.0
        self.consonante_ok = False
        self.ignorar: set[str] = set()
        self.ignorar_hasta = -1.0
        self.cuenta_sonada: set[int] = set()
        self.pausa: g.ListaOpciones | None = None
        self.reanudar_t: float | None = None
        self.raton_abajo: str | None = None
        self.paso = 104 if self.nivel.numero == 1 else 114
        self.tam = 78 if self.nivel.numero == 1 else 56
        self.banda = self._banda()
        self.halo_marco = self._halo_marco()

    # ---- utilidades ----------------------------------------------------------
    @property
    def beat(self) -> float:
        return self.app.audio.beat if self.estado != "preparando" else -1.0

    @property
    def puntaje_total(self) -> int:
        return self.puntaje_previo + self.cancion.puntaje

    def _x(self, posicion: int, n: int) -> float:
        return 672 + (posicion - (n - 1) / 2) * self.paso

    def _banda(self) -> pygame.Surface:
        """Sombra suave detrás de la fila de sílabas (se lee mejor sobre el fondo)."""
        sup = pygame.Surface((640, 170), pygame.SRCALPHA)
        pygame.draw.rect(sup, (12, 8, 30, 140), pygame.Rect(50, 40, 540, 90), border_radius=45)
        for _ in range(4):
            sup = g._desenfocar(sup, 2)
        return sup

    @staticmethod
    def _halo_marco() -> pygame.Surface:
        """Resplandor cian con la forma del marco, para el destello de cada acierto."""
        sup = pygame.Surface((MARCO.w + 90, MARCO.h + 90), pygame.SRCALPHA)
        pygame.draw.rect(sup, (*g.CIAN, 255), sup.get_rect().inflate(-50, -50), border_radius=24)
        for _ in range(4):
            sup = g._desenfocar(sup, 2)
        return sup

    def _estilo(self, texto: str, estado: str) -> pygame.Surface:
        relleno, brillo = {
            "pendiente": (g.GRAFITI, g.MARINO), "activa": (g.GRAFITI, g.CIAN),
            "perfecto": (g.GRAFITI_FRIO, g.CIAN), "bien": (g.GRAFITI_ACIERTO, g.VERDE),
            "fallo": (g.GRAFITI_APAGADO, g.MARINO),
        }[estado]
        return g.rotulo(texto, self.tam, relleno=relleno, grosor=5, brillo=brillo, radio_brillo=14,
                        sombra=4, goteo=True)

    def _margen(self) -> int:
        return 5 + 14 + 4 + 2

    # ---- ciclo -------------------------------------------------------------
    def entrar(self):
        if self.estado == "preparando":
            self.app.audio.asegurar("menu")

    def evento(self, e):
        if e.type == pygame.WINDOWFOCUSLOST and self.estado == "jugando" and self.pausa is None:
            self._abrir_pausa()
            return
        if self.pausa is not None and self.reanudar_t is None:
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_p):
                self._continuar()
                return
            if e.type == pygame.MOUSEMOTION:
                self.app.cursor(self.pausa.evento(e))
            else:
                self.pausa.evento(e)
            return
        if self.reanudar_t is not None:
            return
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_ESCAPE, pygame.K_p):
                if self.estado == "preparando":
                    self._al_menu()
                elif self.estado == "jugando":
                    self._abrir_pausa()
            elif e.key == pygame.K_r and self.app.motor.camara == MotorLSM.FALLO:
                self.app.motor.usar_camara(self.app.indice_camara)
        elif e.type == pygame.MOUSEMOTION:
            self.app.cursor(PLACA_DICC.collidepoint(e.pos) or PLACA_PAUSA.collidepoint(e.pos))
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if PLACA_PAUSA.collidepoint(e.pos):
                self.raton_abajo = "pausa"
            elif PLACA_DICC.collidepoint(e.pos):
                self.raton_abajo = "diccionario"
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            abajo, self.raton_abajo = self.raton_abajo, None
            if abajo == "pausa" and PLACA_PAUSA.collidepoint(e.pos):
                if self.estado == "preparando":
                    self._al_menu()
                else:
                    self._abrir_pausa()
            elif abajo == "diccionario" and PLACA_DICC.collidepoint(e.pos):
                if self.estado == "jugando":
                    self._abrir_pausa(sonido=False)
                self._ir_diccionario()

    def _abrir_pausa(self, sonido: bool = True):
        if self.estado != "jugando":
            return
        self.app.audio.pausar()
        if sonido:
            self.app.audio.efecto("pausa")
        self.pausa = g.ListaOpciones(
            [("Continuar", "continuar"), ("Diccionario", "diccionario"),
             ("Reiniciar nivel", "reiniciar"), ("Menú principal", "menu")],
            centro_x=672, y=330, separacion=70, tam=46, audio=self.app.audio)

    def _continuar(self):
        self.reanudar_t = 1.5
        self.app.cursor(False)

    def _ir_diccionario(self):
        from escenas.diccionario import EscenaDiccionario
        self.app.cursor(False)
        self.app.ir(EscenaDiccionario(self.app, volver=self))

    def _al_menu(self):
        from escenas.menu import EscenaMenu
        self.app.motor.apagar_camara()
        self.app.audio.detener(300)
        self.app.ir(EscenaMenu(self.app))

    # ---- lógica --------------------------------------------------------------
    def actualizar(self, dt):
        self.t += dt
        for nombre in ("sacudida", "destello", "pulso_puntaje", "pulso_combo"):
            setattr(self, nombre, max(0.0, getattr(self, nombre) - dt * 3))
        self._leer_camara()

        if self.pausa is not None:
            self._actualizar_pausa(dt)
            return
        if self.estado == "preparando":
            self._actualizar_preparando()
        elif self.estado == "jugando":
            self._actualizar_jugando()
        elif self.estado == "terminando" and self.t - self.t_fin > 2.8:
            from escenas.resultados import EscenaResultados
            self.app.ir(EscenaResultados(self.app, self.cancion, self.nivel_idx, self.puntaje_previo))
            self.estado = "fuera"

    def _actualizar_pausa(self, dt):
        if self.reanudar_t is not None:
            antes = self.reanudar_t
            self.reanudar_t -= dt
            if math.ceil(antes / 0.5) != math.ceil(max(self.reanudar_t, 0) / 0.5) and self.reanudar_t > 0:
                self.app.audio.efecto("click")
            if self.reanudar_t <= 0:
                self.reanudar_t = None
                self.pausa = None
                self.confirmador.reiniciar()
                self.armador.limpiar()
                self.app.audio.reanudar()
                self.app.audio.efecto("reanudar", 0.6)
            return
        accion = self.pausa.actualizar(dt)
        if accion == "continuar":
            self._continuar()
        elif accion == "diccionario":
            self._ir_diccionario()
        elif accion == "reiniciar":
            self.app.audio.detener(200)
            self.app.ir(EscenaPartida(self.app, self.nivel_idx, self.puntaje_previo))
        elif accion == "menu":
            self._al_menu()

    def _actualizar_preparando(self):
        motor = self.app.motor
        listo = (motor.estado == MotorLSM.LISTO and motor.camara == MotorLSM.ACTIVA
                 and self.imagen_camara is not None)
        if listo and self.t_listo is None:
            self.t_listo = self.t
        if self.t_listo is not None and self.t - self.t_listo > 0.8:
            self.estado = "jugando"
            self.app.audio.tocar(self.nivel.pista)

    def _actualizar_jugando(self):
        beat = self.beat
        for k in range(BEATS_CUENTA):
            if beat >= k and k not in self.cuenta_sonada:
                self.cuenta_sonada.add(k)
                if k < BEATS_CUENTA - 1:
                    self.app.audio.efecto("click_alto" if k == 0 else "click")
                else:
                    self.app.audio.efecto("bocina", 0.8)
        for ev in self.cancion.actualizar(beat):
            if ev.tipo == "turno":
                self._nuevo_turno(ev.indice, beat)
            elif ev.tipo == "fallo":
                o = self.cancion.objetivos[ev.indice]
                self._popup("fallo", self._x(o.posicion, len(self.nivel.filas[o.fila])))
                self.app.audio.efecto("fallo", 0.8)
            elif ev.tipo == "fin":
                self.estado = "terminando"
                self.t_fin = self.t
                self.app.audio.detener(1500)
                self.app.audio.efecto("fanfarria")
                self.app.audio.efecto("aplausos", 0.8)

    def _nuevo_turno(self, indice: int, beat: float):
        anterior = self.cancion.objetivos[indice - 1].texto if indice > 0 else ""
        self.ignorar = set(anterior)
        self.ignorar_hasta = beat + 1.0
        # ~1/3 de segundo sosteniendo la seña, según cuántos cuadros por segundo da la cámara
        cps = self.app.motor.cuadros_por_segundo or 15
        self.confirmador.frames = max(3, min(6, round(cps / 3)))
        self.confirmador.reiniciar()
        self.armador.limpiar()
        self.consonante_ok = False

    def _leer_camara(self):
        cuadro = self.app.motor.cuadro
        if cuadro is None or cuadro.numero == self.ultimo_cuadro:
            return
        self.ultimo_cuadro = cuadro.numero
        alto, ancho = cuadro.imagen.shape[:2]
        cruda = pygame.image.frombuffer(cuadro.imagen.tobytes(), (ancho, alto), "RGB")
        self.imagen_camara = pygame.transform.smoothscale(cruda, FEED.size)
        self.lectura = cuadro.lectura
        if self.estado == "jugando" and self.pausa is None:
            self._procesar(cuadro.lectura.letra)

    def _procesar(self, letra_cruda: str | None):
        letra = self.confirmador.actualizar(letra_cruda)
        beat = self.beat
        i = self.cancion.indice_en(beat)
        if not letra or i is None or i in self.cancion.juicios:
            return
        if letra in self.ignorar and beat < self.ignorar_hasta:
            return
        objetivo = self.cancion.objetivos[i].texto
        if self.nivel.numero == 1:
            if letra == objetivo:
                self._acierto(beat)
            else:
                self._error(f"Esa es la {letra}, busca la {objetivo}")
            return

        ahora = time.monotonic()
        self.armador.caducar(ahora)
        consonante, vocal = objetivo[0], objetivo[1]
        if letra in CONSONANTES:
            if letra == consonante:
                self.armador.agregar(letra, ahora)
                if not self.consonante_ok:
                    self.consonante_ok = True
                    self.app.audio.efecto("consonante")
            else:
                self.armador.limpiar()
                self.consonante_ok = False
                self._error(f"Esa es la {letra}, empieza con la {consonante}")
            return
        if letra in VOCALES:
            silaba = self.armador.agregar(letra, ahora)
            self.consonante_ok = False
            if silaba == objetivo:
                self._acierto(beat)
            elif silaba and len(silaba) == 2:
                self._error(f"Hiciste {silaba}, busca {objetivo}")
            else:
                self._error(f"Primero la {consonante}, luego la {vocal}")

    def _acierto(self, beat: float):
        acierto = self.cancion.acertar(beat)
        if not acierto:
            return
        o = self.cancion.objetivos[self.cancion.indice_en(beat) or 0]
        x = self._x(o.posicion, len(self.nivel.filas[o.fila]))
        self._popup(acierto.juicio, x, f"+{acierto.puntos}" + (f"  x{acierto.multiplicador}" if acierto.multiplicador > 1 else ""))
        self.app.audio.efecto(acierto.juicio)
        if acierto.combo in (10, 20, 30):
            self.app.audio.efecto("bocina", 0.6)
        self.pulso_puntaje = 1.0
        self.pulso_combo = 1.0
        self.destello = 1.0
        self.armador.limpiar()

    def _error(self, mensaje: str):
        self.aviso = (mensaje, g.ROJO, self.t)
        self.sacudida = 1.0
        self.app.audio.efecto("error", 0.6)

    def _popup(self, juicio: str, x: float, extra: str = ""):
        texto, relleno, _ = JUICIOS[juicio]
        self.popups.append(dict(sup=g.rotulo(texto, 50, relleno=relleno, grosor=5, sombra=4),
                                extra=g.rotulo(extra, 18, "pixel", relleno=g.BLANCO, grosor=3) if extra else None,
                                x=x, t0=self.t))

    # ---- dibujo --------------------------------------------------------------
    def dibujar(self, s):
        jugando = self.estado in ("jugando", "terminando")
        beat = self.beat if jugando else self.app.audio.beat
        golpe = g.pulso(beat, 0.25) if jugando and self.pausa is None else 0.0
        dibujar_calle(s, self.app.arte, beat, self.app.arte.personajes_juego, 0.7 * golpe)

        self._dibujar_camara(s, beat)
        self._dibujar_placas(s)
        self._dibujar_marcador(s)
        if self.estado == "preparando":
            self._dibujar_preparando(s)
        else:
            self._dibujar_fila(s, beat)
            self._dibujar_cuenta(s, beat)
            self._dibujar_pista(s, beat)
            self._dibujar_popups(s)
        if self.estado == "terminando":
            avance = (self.t - self.t_fin) / 0.5
            g.dibujar(s, g.rotulo("¡Nivel completado!", 80, relleno=g.GRAFITI, grosor=6, brillo=g.CIAN,
                                  radio_brillo=16, sombra=5), (672, 292), g.rebote(avance))
        if self.pausa is not None:
            self._dibujar_pausa(s, beat)
        else:
            ayuda(s, "Esc o P: pausa   ·   F11: pantalla completa")

    def _dibujar_camara(self, s, beat):
        dx = round(math.sin(self.t * 60) * 6 * self.sacudida)
        feed = FEED.move(dx, 0)
        if self.destello > 0:          # el destello va detrás: se ve alrededor del marco, no sobre ti
            self.halo_marco.set_alpha(int(170 * self.destello))
            s.blit(self.halo_marco, self.halo_marco.get_rect(center=MARCO.move(dx, 0).center))
        pygame.draw.rect(s, (12, 10, 24), feed)
        if self.imagen_camara is not None:
            s.blit(self.imagen_camara, feed)
        s.blit(g.marco(MARCO.w, MARCO.h, 20), MARCO.move(dx, 0))
        if self.estado in ("jugando", "terminando") and self.pausa is None:
            brillo = g.resplandor(26, (90, 230, 255), 40 + 10 * round(12 * g.pulso(beat, 0.3)))
            for esquina in (MARCO.topleft, MARCO.topright, MARCO.bottomleft, MARCO.bottomright):
                s.blit(brillo, brillo.get_rect(center=(esquina[0] + dx + (21 if esquina[0] < 672 else -21),
                                                       esquina[1] + (21 if esquina[1] < 560 else -21))),
                       special_flags=pygame.BLEND_ADD)
        if self.imagen_camara is not None:
            self._dibujar_lectura(s, feed)

    def _dibujar_lectura(self, s, feed):
        lectura = self.lectura
        if lectura is None or lectura.puntos is None:
            g.pastilla(s, "Muestra tu mano a la cámara", (feed.centerx, feed.bottom - 40), 18)
        else:
            g.pastilla(s, f"Veo: {lectura.letra or '—'}", (feed.left + 66, feed.top + 24), 18, color=g.CIAN)
        if self.nivel.numero == 2 and self.armador.consonante:
            r = g.pastilla(s, f"{self.armador.consonante} + ?", (feed.right - 60, feed.top + 24), 20, color=g.AMARILLO)
            resto = self.armador.tiempo_restante(time.monotonic())
            pygame.draw.rect(s, g.AMARILLO, (r.left + 8, r.bottom + 3, int((r.width - 16) * resto), 4), border_radius=2)
        barra = pygame.Rect(feed.left + 14, feed.bottom - 16, feed.width - 28, 8)
        pygame.draw.rect(s, (16, 12, 34), barra, border_radius=4)
        if self.confirmador.progreso > 0:
            pygame.draw.rect(s, g.VERDE, (barra.left, barra.top, int(barra.width * self.confirmador.progreso),
                                          barra.height), border_radius=4)

    def _dibujar_placas(self, s):
        raton = pygame.mouse.get_pos()
        for rect, texto, clave in ((PLACA_DICC, "Diccionario", "diccionario"), (PLACA_PAUSA, "Pausa", "pausa")):
            escala = 1.0
            if self.pausa is None:
                if self.raton_abajo == clave:
                    escala = 0.96
                elif rect.collidepoint(raton):
                    escala = 1.04
            g.dibujar(s, g.placa(rect.w, rect.h), rect.center, escala)
            g.dibujar(s, g.rotulo(texto, 28, "suave", relleno=(g.AMARILLO, g.NARANJA, g.ROSA), grosor=3),
                      (rect.centerx, rect.centery - 3), escala)

    def _dibujar_marcador(self, s):
        g.dibujar(s, g.rotulo("Puntuación:", 30, "suave", relleno=g.BLANCO, grosor=4), (654, 30))
        g.dibujar(s, g.rotulo(f"{self.puntaje_total:04d}", 30, "pixel", relleno=g.BLANCO, grosor=4, sombra=3),
                  (652, 73), 1 + 0.25 * self.pulso_puntaje)
        n_filas = len(self.nivel.filas)
        fila = self.cancion.fila_en(self.beat) if self.estado != "preparando" else None
        r = g.pastilla(s, f"Nivel {self.nivel.numero} · {self.nivel.nombre}", (PLACA_DICC.centerx, 84), 20,
                       color=g.CIAN)
        for k in range(n_filas):
            x = r.centerx + (k - (n_filas - 1) / 2) * 16
            lleno = fila is not None and (k < fila or (k == fila and self.estado == "terminando"))
            actual = fila == k and self.estado == "jugando"
            pygame.draw.circle(s, g.MARINO, (x, r.bottom + 12), 6)
            pygame.draw.circle(s, g.CIAN if lleno else (g.AMARILLO if actual else g.GRIS_OSCURO), (x, r.bottom + 12), 4)
        combo = self.cancion.combo
        if combo >= 2:
            texto = f"Combo {combo}" + (f"  ·  x{self.cancion.multiplicador}" if self.cancion.multiplicador > 1 else "")
            sup = g.rotulo(texto, 22, "suave", relleno=g.AMARILLO, grosor=3)
            g.dibujar(s, sup, (PLACA_PAUSA.centerx, 86), 1 + 0.2 * self.pulso_combo)

    def _dibujar_preparando(self, s):
        motor = self.app.motor
        if motor.estado == MotorLSM.ERROR or motor.camara == MotorLSM.FALLO:
            lineas = [(motor.error or "No pude abrir la cámara.", g.ROJO),
                      ("Revisa que ninguna otra app la esté usando.", g.BLANCO),
                      ("R para reintentar   ·   Esc para volver", g.GRIS)]
        elif motor.estado == MotorLSM.CARGANDO:
            lineas = [("Preparando el detector de manos…", g.BLANCO), ("La primera vez tarda unos segundos.", g.GRIS)]
        elif self.imagen_camara is None:
            lineas = [("Encendiendo la cámara…", g.BLANCO)]
        else:
            lineas = []
        for i, (texto, color) in enumerate(lineas):
            g.dibujar(s, g.rotulo(texto, 22, "suave", relleno=color, grosor=3), (FEED.centerx, FEED.centery - 30 + 34 * i))
        s.blit(self.banda, self.banda.get_rect(center=(672, FILA_Y)))
        titulo = g.rotulo(f"Nivel {self.nivel.numero}: {self.nivel.nombre}", 64, relleno=g.GRAFITI, grosor=5,
                          brillo=g.CIAN, radio_brillo=12, sombra=4)
        g.dibujar(s, titulo, (672, FILA_Y - 6))
        g.pastilla(s, self.nivel.descripcion, (672, PISTA_Y), 19)

    def _dibujar_fila(self, s, beat):
        fila = self.cancion.fila_en(beat)
        if fila is None:
            return
        s.blit(self.banda, self.banda.get_rect(center=(672, FILA_Y + 4)))
        inicio_fila = self.cancion.inicios_fila[fila]
        actual = self.cancion.indice_en(beat)
        objetivos = self.cancion.objetivos_de_fila(fila)
        n = len(objetivos)
        golpe = g.pulso(beat, 0.35)
        margen = self._margen()
        alto_letra = g.fuente("grafiti", self.tam).get_height()
        for k, (i, o) in enumerate(objetivos):
            entrada = g.rebote((beat - inicio_fila - k * 0.4) / 0.6)
            if entrada <= 0:
                continue
            juicio = self.cancion.juicios.get(i)
            if i == actual and juicio is None:
                estado, escala, alfa = "activa", 1.12 + 0.06 * golpe, 255
            elif juicio:
                estado, escala, alfa = juicio, 1.0, 255 if juicio != "fallo" else 170
            else:
                estado, escala, alfa = "pendiente", 0.9, 190
            sup = self._estilo(o.texto, estado)
            escala *= entrada
            x = self._x(o.posicion, n)
            w, h = sup.get_size()
            pos = (x - w * escala / 2, FILA_Y - (margen + alto_letra / 2) * escala)
            sup_esc = pygame.transform.smoothscale(sup, (max(1, round(w * escala)), max(1, round(h * escala))))
            if alfa < 255:
                sup_esc.set_alpha(alfa)
            s.blit(sup_esc, pos)
            if estado == "activa" and self.nivel.numero == 2 and self.consonante_ok:
                encendida = self._estilo(o.texto, "perfecto")
                encendida = pygame.transform.smoothscale(encendida, sup_esc.get_size())
                ancho_c = (margen + g.fuente("grafiti", self.tam).size(o.texto[0])[0]) * escala
                s.blit(encendida, pos, area=pygame.Rect(0, 0, round(ancho_c), encendida.get_height()))
        self._dibujar_microfono(s, beat, fila, objetivos)
        if actual is not None and self.cancion.juicios.get(actual) is None:
            self._dibujar_tiempo(s, beat, self.cancion.objetivos[actual], n)

    def _dibujar_microfono(self, s, beat, fila, objetivos):
        n = len(objetivos)
        fase = beat % 1.0
        salto = 4 * fase * (1 - fase)
        inicio_fila = self.cancion.inicios_fila[fila]
        primero = objetivos[0][1]
        if beat < primero.inicio:
            x = self._x(0, n)
        else:
            actual = self.cancion.indice_en(beat)
            if actual is None or self.cancion.objetivos[actual].fila != fila:
                x = self._x(n - 1, n)
            else:
                o = self.cancion.objetivos[actual]
                x = self._x(o.posicion, n)
                if beat >= o.fin - 1 and o.posicion < n - 1:
                    x = x + (self._x(o.posicion + 1, n) - x) * fase
        aparece = min(1.0, max(0.0, (beat - inicio_fila) / 0.5))
        mic = g.microfono(3, False)
        g.dibujar(s, mic, (x, FILA_Y - 78 - 30 * salto), alfa=int(255 * aparece))

    def _dibujar_tiempo(self, s, beat, objetivo, n):
        """Barra bajo la sílaba activa: lo que queda del turno, con una marca por beat."""
        x = self._x(objetivo.posicion, n)
        largo = objetivo.fin - objetivo.inicio
        avance = min(1.0, max(0.0, (beat - objetivo.inicio) / largo))
        barra = pygame.Rect(0, 0, 86, 9)
        barra.center = (round(x), FILA_Y + 52)
        pygame.draw.rect(s, g.MARINO, barra.inflate(4, 4), border_radius=6)
        color = g.CIAN if avance <= 0.5 else (g.AMARILLO if avance < 0.8 else g.ROJO)
        pygame.draw.rect(s, color, (barra.left, barra.top, round(barra.w * (1 - avance)), barra.h), border_radius=4)
        for k in range(1, int(largo)):
            xk = barra.left + barra.w * k / largo
            pygame.draw.line(s, g.MARINO, (xk, barra.top), (xk, barra.bottom - 1), 2)

    def _dibujar_cuenta(self, s, beat):
        if not 0 <= beat < BEATS_CUENTA:
            return
        k = int(beat)
        texto = "¡YA!" if k == BEATS_CUENTA - 1 else str(BEATS_CUENTA - 1 - k)
        escala = 1.35 - 0.35 * g.salida_suave((beat - k) / 0.25)
        s.blit(self.banda, self.banda.get_rect(center=(672, FILA_Y + 4)))
        g.dibujar(s, g.rotulo(texto, 110, relleno=g.GRAFITI, grosor=6, brillo=g.CIAN, radio_brillo=16, sombra=5),
                  (672, FILA_Y), escala)
        g.dibujar(s, g.rotulo(f"Nivel {self.nivel.numero}: {self.nivel.nombre}", 34, "suave", grosor=4),
                  (672, 182), alfa=int(255 * (1 - max(0.0, beat - 3))))

    def _dibujar_pista(self, s, beat):
        if self.aviso and self.t - self.aviso[2] < 1.1:
            g.pastilla(s, self.aviso[0], (672, PISTA_Y), 19, color=(255, 214, 220), fondo=(90, 16, 40), alfa=230)
            return
        i = self.cancion.indice_en(beat)
        if i is None or i in self.cancion.juicios or self.estado != "jugando":
            return
        objetivo = self.cancion.objetivos[i].texto
        if self.nivel.numero == 1:
            texto = f"Haz la seña de la {objetivo}"
        elif self.consonante_ok:
            texto = f"¡Eso! Ahora la {objetivo[1]}"
        else:
            texto = f"{objetivo}: primero la {objetivo[0]}, luego la {objetivo[1]}"
        g.pastilla(s, texto, (672, PISTA_Y), 19)

    def _dibujar_popups(self, s):
        vivos = []
        for p in self.popups:
            edad = self.t - p["t0"]
            if edad > 0.9:
                continue
            vivos.append(p)
            alfa = 255 if edad < 0.6 else int(255 * (0.9 - edad) / 0.3)
            y = 172 - 24 * g.salida_suave(edad / 0.9)
            g.dibujar(s, p["sup"], (p["x"], y), 1.4 - 0.4 * g.salida_suave(edad / 0.15), alfa)
            if p["extra"] is not None:
                g.dibujar(s, p["extra"], (p["x"], y + 38), 1.0, alfa)
        self.popups = vivos

    def _dibujar_pausa(self, s, beat):
        g.velo(s, 170)
        if self.reanudar_t is not None:
            numero = max(1, math.ceil(self.reanudar_t / 0.5))
            fase = (self.reanudar_t % 0.5) / 0.5
            g.dibujar(s, g.rotulo(str(numero), 140, relleno=g.GRAFITI, grosor=6, brillo=g.CIAN, radio_brillo=16,
                                  sombra=5), (672, 330), 1.0 + 0.3 * fase)
            g.dibujar(s, g.rotulo("¡Prepárate!", 40, "suave", grosor=4), (672, 450))
            return
        panel = g.panel(560, 440)
        s.blit(panel, panel.get_rect(center=(672, 400)))
        g.dibujar(s, g.rotulo("Pausa", 72, relleno=g.GRAFITI, grosor=6, brillo=g.CIAN, radio_brillo=14, sombra=5),
                  (672, 212))
        self.pausa.dibujar(s, self.t * 1.4)          # la música está en pausa: pulso propio
        ayuda(s, "Flechas o ratón para elegir   ·   Enter aceptar   ·   Esc continuar")
