"""
Todo lo que se dibuja en Bars & Sings: fuentes, textos estilo grafiti, placas de metal,
el micrófono indicador, los personajes y las listas de opciones.
"""
from __future__ import annotations

import math
import os
import random
from functools import lru_cache

import cv2
import numpy as np
import pygame

ANCHO, ALTO = 1344, 756
CARPETA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # game-client/
ASSETS = os.path.join(CARPETA, "assets")

# ---- Paleta (tomada de los diseños) ------------------------------------------
MARINO = (27, 21, 48)
MARINO_SUAVE = (44, 38, 78)
BLANCO = (246, 246, 250)
GRIS = (176, 184, 198)
GRIS_OSCURO = (96, 104, 122)
AMARILLO = (255, 214, 64)
NARANJA = (255, 140, 46)
ROSA = (240, 72, 136)
CIAN = (72, 218, 255)
VERDE = (96, 232, 132)
ROJO = (255, 86, 96)
ACERO_CLARO = (222, 229, 235)
ACERO = (176, 187, 199)
ACERO_OSCURO = (120, 134, 150)
CONTORNO_METAL = (30, 33, 50)
PANEL = (85, 101, 118)
TARJETA = (214, 225, 232)

GRAFITI = (AMARILLO, NARANJA, ROSA)            # relleno principal de los rótulos
GRAFITI_ACIERTO = ((210, 255, 200), VERDE, (24, 160, 110))
GRAFITI_FRIO = ((190, 250, 255), CIAN, (60, 120, 255))
GRAFITI_APAGADO = ((200, 200, 214), (150, 152, 170), (110, 112, 134))

FUENTES = {
    "grafiti": "LuckiestGuy-Regular.ttf",
    "suave": "LilitaOne-Regular.ttf",
    "pixel": "PressStart2P-Regular.ttf",
}


# ============================================================================
# Utilidades
# ============================================================================
def ruta(*partes: str) -> str:
    return os.path.join(ASSETS, *partes)


def imagen(*partes: str) -> pygame.Surface:
    return pygame.image.load(ruta(*partes)).convert_alpha()


def desde_cv(bgra: np.ndarray) -> pygame.Surface:
    """Imagen de OpenCV (BGR o BGRA) a superficie de pygame con transparencia."""
    if bgra.shape[2] == 3:
        bgra = np.dstack([bgra, np.full(bgra.shape[:2], 255, np.uint8)])
    rgba = np.ascontiguousarray(bgra[:, :, [2, 1, 0, 3]])
    return pygame.image.frombuffer(rgba.tobytes(), (rgba.shape[1], rgba.shape[0]), "RGBA").convert_alpha()


def pulso(beat: float, caida: float = 0.3) -> float:
    """1 justo en el beat y baja a 0 en `caida` beats."""
    fase = beat % 1.0 if beat >= 0 else 1.0
    return max(0.0, 1.0 - fase / caida)


def acercar(actual: float, objetivo: float, dt: float, rapidez: float = 14.0) -> float:
    """Suavizado exponencial: se puede interrumpir a mitad sin saltos."""
    return objetivo + (actual - objetivo) * math.exp(-rapidez * dt)


def salida_suave(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def rebote(t: float) -> float:
    """Sobrepasa un poco y regresa (para los textos que 'saltan')."""
    t = min(max(t, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def dibujar(destino: pygame.Surface, sup: pygame.Surface, pos, escala: float = 1.0,
            alfa: int = 255, ancla: str = "center") -> pygame.Rect:
    if escala != 1.0:
        w, h = sup.get_size()
        sup = pygame.transform.smoothscale(sup, (max(1, round(w * escala)), max(1, round(h * escala))))
    if alfa < 255:
        sup = sup.copy()
        sup.set_alpha(max(0, alfa))
    rect = sup.get_rect(**{ancla: (round(pos[0]), round(pos[1]))})
    destino.blit(sup, rect)
    return rect


def velo(destino: pygame.Surface, alfa: int = 160, color=(10, 6, 24)):
    capa = pygame.Surface(destino.get_size(), pygame.SRCALPHA)
    capa.fill((*color, alfa))
    destino.blit(capa, (0, 0))


@lru_cache(maxsize=None)
def fuente(nombre: str, tam: int) -> pygame.font.Font:
    archivo = ruta("fuentes", FUENTES[nombre])
    if os.path.exists(archivo):
        return pygame.font.Font(archivo, tam)
    return pygame.font.SysFont("arialblack,arial", tam, bold=True)


def _degradado_vertical(tam, colores) -> pygame.Surface:
    w, h = tam
    columna = pygame.Surface((1, max(h, 1)), pygame.SRCALPHA)
    tramos = len(colores) - 1
    for y in range(h):
        t = y / max(h - 1, 1) * tramos
        i = min(int(t), tramos - 1)
        f = t - i
        c = [round(a + (b - a) * f) for a, b in zip(colores[i], colores[i + 1])]
        columna.set_at((0, y), (*c, 255))
    return pygame.transform.scale(columna, (max(w, 1), max(h, 1)))


def _tintar(mascara: pygame.Surface, color) -> pygame.Surface:
    sup = mascara.copy()
    sup.fill((*color[:3], 255), special_flags=pygame.BLEND_RGBA_MULT)
    return sup


def _dilatar(mascara: pygame.Surface, radio: int) -> pygame.Surface:
    """Agranda una máscara blanca `radio` pixeles en todas direcciones."""
    w, h = mascara.get_size()
    salida = pygame.Surface((w + 2 * radio, h + 2 * radio), pygame.SRCALPHA)
    for dx in range(-radio, radio + 1):
        for dy in range(-radio, radio + 1):
            if dx * dx + dy * dy <= radio * radio + radio:
                salida.blit(mascara, (radio + dx, radio + dy))
    return salida


def _desenfocar(sup: pygame.Surface, factor: int = 4) -> pygame.Surface:
    w, h = sup.get_size()
    chica = pygame.transform.smoothscale(sup, (max(1, w // factor), max(1, h // factor)))
    chica = pygame.transform.smoothscale(chica, (max(1, w // (factor // 2 or 1)), max(1, h // (factor // 2 or 1))))
    return pygame.transform.smoothscale(chica, (w, h))


# ============================================================================
# Rótulos
# ============================================================================
@lru_cache(maxsize=1024)
def rotulo(texto: str, tam: int, familia: str = "grafiti", relleno=BLANCO, contorno=MARINO,
           grosor: int = 4, brillo=None, radio_brillo: int = 10, sombra: int = 0,
           goteo: bool = False) -> pygame.Surface:
    """Texto con contorno, relleno liso o en degradado, sombra, brillo exterior y escurrido."""
    letra = fuente(familia, tam)
    mascara = letra.render(texto, True, (255, 255, 255))
    if goteo:
        mascara = _con_goteo(mascara, texto, tam)
    w, h = mascara.get_size()
    if isinstance(relleno[0], (tuple, list)):
        cuerpo = _degradado_vertical((w, h), relleno)
        cuerpo.blit(mascara, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    else:
        cuerpo = _tintar(mascara, relleno)

    margen = grosor + (radio_brillo if brillo else 0) + sombra + 2
    salida = pygame.Surface((w + 2 * margen, h + 2 * margen), pygame.SRCALPHA)
    silueta = _dilatar(mascara, grosor) if grosor else mascara
    if brillo:
        r_halo = radio_brillo // 2
        halo = _desenfocar(_tintar(_dilatar(silueta, r_halo), brillo), 4)
        halo.set_alpha(140)
        salida.blit(halo, (margen - grosor - r_halo, margen - grosor - r_halo))
        r_anillo = max(2, radio_brillo // 3)
        anillo = _tintar(_dilatar(silueta, r_anillo), brillo)
        salida.blit(anillo, (margen - grosor - r_anillo, margen - grosor - r_anillo))
    if contorno:
        borde = _tintar(silueta, contorno)
        if sombra:
            salida.blit(borde, (margen - grosor, margen - grosor + sombra))
        salida.blit(borde, (margen - grosor, margen - grosor))
    salida.blit(cuerpo, (margen, margen))
    return salida


def _con_goteo(mascara: pygame.Surface, texto: str, tam: int) -> pygame.Surface:
    """Agrega escurridos de pintura debajo de las letras."""
    w, h = mascara.get_size()
    extra = int(tam * 0.45)
    angosta = w < tam * 0.55                 # una "I" con escurrido al centro parece "!"
    salida = pygame.Surface((w, h + extra), pygame.SRCALPHA)
    salida.blit(mascara, (0, 0))
    alfa = pygame.surfarray.array_alpha(mascara)          # (w, h)
    azar = random.Random(texto)
    ancho_gota = max(3, tam // 12)
    for x in range(ancho_gota, w - ancho_gota, max(6, tam // 4)):
        if azar.random() > 0.45 or (angosta and abs(x - w / 2) < w * 0.3):
            continue
        columna = np.flatnonzero(alfa[x] > 200)
        if len(columna) == 0:
            continue
        y0 = int(columna.max()) - 2
        largo = azar.randint(tam // 8, extra - ancho_gota)
        pygame.draw.line(salida, (255, 255, 255), (x, y0), (x, y0 + largo), ancho_gota)
        pygame.draw.circle(salida, (255, 255, 255), (x, y0 + largo), ancho_gota * 0.8)
    return salida


# ============================================================================
# Piezas de metal
# ============================================================================
def _remaches(sup, puntos, radio=3):
    for x, y in puntos:
        pygame.draw.circle(sup, CONTORNO_METAL, (x, y), radio + 1)
        pygame.draw.circle(sup, ACERO_CLARO, (x, y), radio)
        pygame.draw.circle(sup, (255, 255, 255), (x - 1, y - 1), max(1, radio // 2))


@lru_cache(maxsize=64)
def placa(w: int, h: int, colgante: bool = True) -> pygame.Surface:
    """Letrero de metal como los botones de arriba del diseño."""
    sup = pygame.Surface((w, h), pygame.SRCALPHA)
    cuerpo = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(sup, CONTORNO_METAL, cuerpo, border_radius=8)
    interior = cuerpo.inflate(-6, -6)
    sup.blit(_degradado_vertical(interior.size, (ACERO_CLARO, (196, 205, 214))), interior)
    pygame.draw.rect(sup, CONTORNO_METAL, cuerpo, 3, border_radius=8)
    pygame.draw.line(sup, (255, 255, 255), (interior.left + 4, interior.top + 1), (interior.right - 5, interior.top + 1), 2)
    pygame.draw.line(sup, ACERO_OSCURO, (interior.left + 4, interior.bottom - 2), (interior.right - 5, interior.bottom - 2), 3)
    # esquinas inferiores con escuadra, como en el diseño
    for x in (interior.left + 2, interior.right - 16):
        esquina = pygame.Rect(x, interior.bottom - 16, 14, 14)
        pygame.draw.rect(sup, ACERO, esquina, border_radius=2)
        pygame.draw.rect(sup, CONTORNO_METAL, esquina, 2, border_radius=2)
    if colgante:
        _remaches(sup, [(interior.left + 10, interior.top + 9), (interior.right - 10, interior.top + 9)], 3)
    return sup


@lru_cache(maxsize=16)
def marco(w: int, h: int, grosor: int = 18) -> pygame.Surface:
    """Marco de metal con escuadras y remaches; el centro queda transparente."""
    sup = pygame.Surface((w, h), pygame.SRCALPHA)
    externo = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(sup, CONTORNO_METAL, externo, border_radius=10)
    banda = externo.inflate(-6, -6)
    sup.blit(_degradado_vertical(banda.size, (ACERO_CLARO, ACERO, ACERO_OSCURO)), banda)
    hueco = externo.inflate(-2 * grosor, -2 * grosor)
    pygame.draw.rect(sup, CONTORNO_METAL, hueco.inflate(6, 6), border_radius=4)
    pygame.draw.rect(sup, (0, 0, 0, 0), hueco)
    pygame.draw.rect(sup, CONTORNO_METAL, externo, 3, border_radius=10)
    pygame.draw.line(sup, (255, 255, 255), (12, 4), (w - 13, 4), 2)
    lado = grosor + 22
    for cx, cy in ((0, 0), (w - lado, 0), (0, h - lado), (w - lado, h - lado)):
        esquina = pygame.Rect(cx, cy, lado, lado)
        pygame.draw.rect(sup, (150, 162, 178), esquina, border_radius=6)
        pygame.draw.rect(sup, CONTORNO_METAL, esquina, 3, border_radius=6)
        pygame.draw.line(sup, (236, 240, 245), (cx + 5, cy + 4), (cx + lado - 6, cy + 4), 2)
        _remaches(sup, [(cx + 10, cy + 10), (cx + lado - 10, cy + lado - 10)], 3)
    return sup


@lru_cache(maxsize=16)
def panel(w: int, h: int) -> pygame.Surface:
    """Panel grande de lámina (diccionario, pausa, resultados)."""
    sup = pygame.Surface((w, h), pygame.SRCALPHA)
    r = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(sup, CONTORNO_METAL, r, border_radius=14)
    banda = r.inflate(-4, -4)
    sup.blit(_degradado_vertical(banda.size, ((211, 220, 227), (165, 178, 187), (131, 147, 160))), banda)
    interior = r.inflate(-26, -26)
    pygame.draw.rect(sup, (45, 50, 70), interior.inflate(4, 4), border_radius=8)
    pygame.draw.rect(sup, PANEL, interior, border_radius=6)
    pygame.draw.rect(sup, (67, 78, 98), interior, 3, border_radius=6)
    pygame.draw.rect(sup, CONTORNO_METAL, r, 3, border_radius=14)
    _remaches(sup, [(8, 8), (w - 9, 8), (8, h - 9), (w - 9, h - 9)], 3)
    return sup


@lru_cache(maxsize=8)
def tarjeta(w: int, h: int, resaltada: bool = False) -> pygame.Surface:
    sup = pygame.Surface((w, h), pygame.SRCALPHA)
    r = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(sup, (36, 38, 60), r, border_radius=8)
    interior = r.inflate(-6, -6)
    pygame.draw.rect(sup, (150, 166, 180), interior, border_radius=5)
    pygame.draw.rect(sup, (250, 252, 255) if resaltada else TARJETA,
                     interior.inflate(0, -4).move(0, -2), border_radius=5)
    pygame.draw.line(sup, (245, 250, 254), (interior.left + 3, interior.top + 1), (interior.right - 4, interior.top + 1), 2)
    pygame.draw.line(sup, (245, 250, 254), (interior.left + 1, interior.top + 3), (interior.left + 1, interior.bottom - 6), 2)
    return sup


@lru_cache(maxsize=32)
def tecla(texto: str, tam: int = 14) -> pygame.Surface:
    """Tecla de teclado dibujada (para las ayudas 'B volver al menú')."""
    letra = rotulo(texto, tam, "pixel", relleno=(40, 44, 62), contorno=None, grosor=0)
    w, h = letra.get_width() + 18, letra.get_height() + 12
    sup = pygame.Surface((w, h), pygame.SRCALPHA)
    r = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(sup, CONTORNO_METAL, r, border_radius=6)
    pygame.draw.rect(sup, (120, 132, 148), r.inflate(-4, -4), border_radius=4)
    pygame.draw.rect(sup, ACERO_CLARO, r.inflate(-4, -8).move(0, -2), border_radius=4)
    sup.blit(letra, letra.get_rect(center=(w // 2, h // 2 - 1)))
    return sup


def pastilla(destino, texto, centro, tam=18, familia="suave", color=BLANCO, fondo=MARINO,
             alfa=215, borde=None, relleno=(16, 7)) -> pygame.Rect:
    sup = rotulo(texto, tam, familia, relleno=color, contorno=None, grosor=0)
    rect = sup.get_rect(center=centro).inflate(relleno[0] * 2, relleno[1] * 2)
    capa = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(capa, (*fondo, alfa), capa.get_rect(), border_radius=rect.height // 2)
    if borde:
        pygame.draw.rect(capa, (*borde, 255), capa.get_rect(), 2, border_radius=rect.height // 2)
    destino.blit(capa, rect)
    destino.blit(sup, sup.get_rect(center=rect.center))
    return rect


@lru_cache(maxsize=16)
def resplandor(radio: int, color, intensidad: int = 160) -> pygame.Surface:
    """Luz radial para sumar (BLEND_ADD): faroles, flashes."""
    tam = radio * 2
    y, x = np.mgrid[0:tam, 0:tam]
    d = np.sqrt((x - radio + 0.5) ** 2 + (y - radio + 0.5) ** 2) / radio
    a = np.clip(1 - d, 0, 1) ** 2 * intensidad
    rgb = np.dstack([a * color[0] / 255, a * color[1] / 255, a * color[2] / 255]).astype(np.uint8)
    sup = pygame.Surface((tam, tam))
    pygame.surfarray.blit_array(sup, rgb.transpose(1, 0, 2))
    return sup


# ============================================================================
# Micrófono indicador (pixel art dibujado aquí)
# ============================================================================
@lru_cache(maxsize=4)
def microfono(escala: int = 3, con_flecha: bool = True) -> pygame.Surface:
    base = pygame.Surface((34, 24), pygame.SRCALPHA)
    if con_flecha:
        pygame.draw.polygon(base, MARINO, [(0, 6), (9, 12), (0, 18)])
        pygame.draw.polygon(base, AMARILLO, [(1, 8), (7, 12), (1, 16)])
    ox = 10
    # mango
    pygame.draw.line(base, (16, 16, 26), (ox + 2, 21), (ox + 10, 13), 6)
    pygame.draw.line(base, (70, 72, 92), (ox + 3, 19), (ox + 9, 13), 1)
    pygame.draw.circle(base, (16, 16, 26), (ox + 2, 21), 3)
    # cuello
    pygame.draw.line(base, (16, 16, 26), (ox + 9, 15), (ox + 13, 11), 8)
    pygame.draw.line(base, (150, 158, 176), (ox + 9, 14), (ox + 12, 11), 4)
    # cabeza con rejilla
    centro = (ox + 16, 7)
    pygame.draw.circle(base, (16, 16, 26), centro, 7)
    pygame.draw.circle(base, (196, 202, 216), centro, 6)
    rejilla = pygame.Surface((13, 13), pygame.SRCALPHA)
    for k in range(-13, 14, 3):
        pygame.draw.line(rejilla, (120, 128, 148), (k, 0), (k + 13, 13), 1)
        pygame.draw.line(rejilla, (120, 128, 148), (k + 13, 0), (k, 13), 1)
    recorte = pygame.Surface((13, 13), pygame.SRCALPHA)
    pygame.draw.circle(recorte, (255, 255, 255), (6, 6), 6)
    rejilla.blit(recorte, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    base.blit(rejilla, (centro[0] - 6, centro[1] - 6))
    pygame.draw.arc(base, (255, 255, 255), pygame.Rect(centro[0] - 5, centro[1] - 5, 8, 8), 1.6, 3.0, 2)

    grande = pygame.transform.scale(base, (base.get_width() * escala, base.get_height() * escala))
    margen = 8 * escala // 3 + 4
    salida = pygame.Surface((grande.get_width() + 2 * margen, grande.get_height() + 2 * margen), pygame.SRCALPHA)
    halo = _desenfocar(_tintar(_dilatar(grande, 4), CIAN), 4)
    salida.blit(halo, (margen - 4, margen - 4))
    salida.blit(grande, (margen, margen))
    return salida


# ============================================================================
# Personajes y fondo
# ============================================================================
class Personaje:
    """Sprite de la rama de personajes, escalado como en el diseño y con 'cabeceo' al ritmo."""

    PASOS = 6

    def __init__(self, archivo: str, escala: float, esquina, espejo: bool = False,
                 estiramiento: float = 0.014):
        bgra = cv2.imread(ruta("sprites", "personajes", archivo), cv2.IMREAD_UNCHANGED)
        if espejo:
            bgra = bgra[:, ::-1]
        chico = cv2.resize(bgra, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
        ys, xs = np.where(chico[:, :, 3] > 0)
        chico = chico[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        self.base = desde_cv(chico)
        w, h = self.base.get_size()
        self.pies = (esquina[0] + w / 2, esquina[1] + h)
        self.cuadros = [pygame.transform.smoothscale(
            self.base, (w, round(h * (1 + estiramiento * i / (self.PASOS - 1))))) for i in range(self.PASOS)]

    def dibujar(self, destino: pygame.Surface, intensidad: float):
        i = min(self.PASOS - 1, max(0, round(intensidad * (self.PASOS - 1))))
        sup = self.cuadros[i]
        destino.blit(sup, sup.get_rect(midbottom=(round(self.pies[0]), round(self.pies[1]))))


class FondoConGolpe:
    """El callejón, con un leve 'zoom' en cada golpe del bombo."""

    NIVELES = (1.0, 1.004, 1.008, 1.012)

    def __init__(self, sup: pygame.Surface):
        w, h = sup.get_size()
        self.cuadros = []
        for z in self.NIVELES:
            if z == 1.0:
                self.cuadros.append(sup)
                continue
            gw, gh = round(w * z), round(h * z)
            grande = pygame.transform.smoothscale(sup, (gw, gh))
            self.cuadros.append(grande.subsurface(pygame.Rect((gw - w) // 2, (gh - h) // 2, w, h)).copy())

    def dibujar(self, destino: pygame.Surface, intensidad: float):
        i = min(len(self.cuadros) - 1, max(0, round(intensidad * (len(self.cuadros) - 1))))
        destino.blit(self.cuadros[i], (0, 0))


# ============================================================================
# Lista de opciones con el micrófono como indicador
# ============================================================================
class ListaOpciones:
    """Opciones verticales. El micrófono marca la elegida; se usa con ratón o teclado."""

    def __init__(self, opciones: list[tuple[str, str]], centro_x: int, y: int, separacion: int,
                 tam: int = 58, audio=None):
        self.opciones = opciones
        self.centro_x = centro_x
        self.y = y
        self.separacion = separacion
        self.tam = tam
        self.audio = audio
        self.seleccion = 0
        self.mic_y = float(self._centro_y(0))
        self.mic_x = float(self._mic_x_para(0))
        self.presionada: int | None = None
        self.t_presion = 0.0
        self._lista_para: str | None = None
        self.raton_abajo: int | None = None

    def _centro_y(self, i: int) -> int:
        return self.y + i * self.separacion

    def _superficie(self, i: int, elegida: bool) -> pygame.Surface:
        texto = self.opciones[i][0]
        if elegida:
            return rotulo(texto, self.tam, "grafiti", relleno=GRAFITI, grosor=5, brillo=CIAN,
                          radio_brillo=12, sombra=3)
        return rotulo(texto, self.tam, "grafiti", relleno=BLANCO, grosor=5, sombra=4)

    def _mic_x_para(self, i: int) -> float:
        """Centro del micrófono: pegado a la izquierda de la primera letra."""
        sup = self._superficie(i, True)
        relleno = 5 + 12 + 3 + 2                      # margen transparente del rótulo (contorno+brillo+sombra)
        return self.centro_x - sup.get_width() / 2 + relleno - microfono().get_width() / 2 - 8

    def caja(self, i: int) -> pygame.Rect:
        sup = self._superficie(i, False)
        r = sup.get_rect(center=(self.centro_x, self._centro_y(i)))
        return r.inflate(40, max(0, 64 - r.height))

    def _elegir(self, i: int):
        if i != self.seleccion and self.audio:
            self.audio.efecto("mover", 0.7)
        self.seleccion = i

    def activar(self, i: int):
        if self.presionada is None:
            self.seleccion = i
            self.presionada = i
            self.t_presion = 0.0
            if self.audio:
                self.audio.efecto("aceptar")

    def evento(self, e: pygame.event.Event) -> bool:
        """Regresa True si el ratón está sobre una opción (para el cursor de mano)."""
        if self.presionada is not None:
            return False
        if e.type == pygame.MOUSEMOTION:
            for i in range(len(self.opciones)):
                if self.caja(i).collidepoint(e.pos):
                    self._elegir(i)
                    return True
            return False
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i in range(len(self.opciones)):
                if self.caja(i).collidepoint(e.pos):
                    self.raton_abajo = i
                    self._elegir(i)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            abajo, self.raton_abajo = self.raton_abajo, None
            if abajo is not None and self.caja(abajo).collidepoint(e.pos):
                self.activar(abajo)
        elif e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_UP, pygame.K_w):
                self._elegir((self.seleccion - 1) % len(self.opciones))
            elif e.key in (pygame.K_DOWN, pygame.K_s):
                self._elegir((self.seleccion + 1) % len(self.opciones))
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.activar(self.seleccion)
        return False

    def actualizar(self, dt: float) -> str | None:
        """Mueve el micrófono; al terminar la animación de 'presionar' regresa la acción."""
        self.mic_y = acercar(self.mic_y, self._centro_y(self.seleccion), dt, 18)
        self.mic_x = acercar(self.mic_x, self._mic_x_para(self.seleccion), dt, 18)
        if self.presionada is not None:
            self.t_presion += dt
            if self.t_presion >= 0.16:
                accion = self.opciones[self.presionada][1]
                self.presionada = None
                return accion
        return None

    def dibujar(self, destino: pygame.Surface, beat: float):
        golpe = pulso(beat, 0.35)
        for i in range(len(self.opciones)):
            elegida = i == self.seleccion
            sup = self._superficie(i, elegida)
            escala = 1.0
            if elegida:
                escala = 1.0 + 0.035 * golpe
            if self.presionada == i or self.raton_abajo == i:
                escala = 0.96
            dibujar(destino, sup, (self.centro_x, self._centro_y(i)), escala)
        dibujar(destino, microfono(), (self.mic_x, self.mic_y - 6 * golpe))
