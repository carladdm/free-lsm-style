"""
Reglas geométricas para reconocer el abecedario de la Lengua de Señas Mexicana (LSM)
a partir de los 21 puntos (landmarks) de MediaPipe Hands. No hay entrenamiento:
todo sale de ángulos, distancias y orientaciones de la mano.

Numeración de MediaPipe:
    0 muñeca
    1-4   pulgar   (CMC, MCP, IP, punta)
    5-8   índice   (MCP, PIP, DIP, punta)
    9-12  medio
    13-16 anular
    17-20 meñique

Si una letra no te sale bien, abre el panel de depuración (tecla D), mira los
valores con tu mano y ajusta los números del diccionario UMBRALES.
"""
from __future__ import annotations

import math
import os
import sys
import time
import urllib.request
from dataclasses import dataclass

import cv2
import numpy as np
import mediapipe as mp

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None


# ============================================================================
# Reglas geométricas (rasgos de la mano y clasificación por reglas)
# ============================================================================
DEDOS = {
    "indice": (5, 6, 7, 8),
    "medio": (9, 10, 11, 12),
    "anular": (13, 14, 15, 16),
    "menique": (17, 18, 19, 20),
}
NOMBRES = list(DEDOS)

# Distancias en "tamaños de mano" (muñeca -> nudillo del medio = 1.0); ángulos en grados.
UMBRALES = {
    "dedo_recto_max": 55,   # flexión PIP + DIP máxima para que un dedo cuente como recto
    "mcp_recto_max": 50,    # flexión máxima en el nudillo para que cuente como extendido
    "toque": 0.32,          # dos puntas "se tocan" si están más cerca que esto
    "pulgar_fuera": 0.45,   # punta del pulgar lejos del nudillo del índice...
    "pulgar_fuera_u": 1.15, # ...y por fuera del índice (no cruzado sobre la palma) = pulgar abierto
    "separacion_v": 1.45,   # (puntas índice-medio) / (nudillos índice-medio): V si es mayor, U si no
    "puntas_altas": 1.00,   # altura media de las puntas: mano redondeada (C/O) vs puño (A/E/S/T)
    "angulo_l": 45,         # ángulo mínimo pulgar-índice para L
    "pulgar_lado_a": 0.95,  # posición lateral del pulgar: > esto = al costado del índice (A)
    "pulgar_t": 0.70,       # posición lateral mínima para T (pulgar entre índice y medio)
}

# Letras que salen solo con la forma de la mano
LETRAS_ESTATICAS = "A B C D E F G H I L M N O P R S T U V W Y".split()
# Letras que necesitan movimiento: (forma base, letra)
LETRAS_MOVIMIENTO = {"I": "J", "D": "Z", "N": "Ñ", "L": "LL", "R": "RR"}


def _angulo(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    c = float(np.dot(a, b) / (na * nb))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def _direccion(v: np.ndarray) -> str:
    """Dirección en la imagen (y crece hacia abajo)."""
    x, y = float(v[0]), float(v[1])
    if abs(y) >= abs(x):
        return "arriba" if y < 0 else "abajo"
    return "lado"


@dataclass
class Rasgos:
    flex_dedo: dict        # flexión PIP + DIP por dedo
    flex_mcp: dict         # flexión en el nudillo por dedo
    extendido: dict        # True/False por dedo
    pulgar_fuera: bool
    pulgar_u: float        # posición lateral de la punta del pulgar: 0 = meñique, 1 = índice
    pulgar_v: float        # altura de la punta del pulgar: 0 = muñeca, 1 = nudillos
    puntas_v: float        # altura media de las puntas de índice, medio y anular
    dir_mano: str
    dir_indice: str
    ang_pulgar_indice: float
    cruzados: bool         # índice cruzado sobre el medio (R)
    sep_im: float          # separación índice-medio
    puntos: np.ndarray
    tam_mano: float

    def d(self, a: int, b: int) -> float:
        """Distancia entre dos landmarks en tamaños de mano."""
        return float(np.linalg.norm(self.puntos[a] - self.puntos[b]) / self.tam_mano)

    def toca(self, a: int, b: int, factor: float = 1.0) -> bool:
        return self.d(a, b) < UMBRALES["toque"] * factor


def calcular_rasgos(mundo, imagen_px) -> Rasgos:
    """
    mundo:     (21, 3) coordenadas 3D de la mano (world landmarks de MediaPipe, en metros)
    imagen_px: (21, 2) coordenadas en píxeles de la imagen (para saber hacia dónde apunta)
    """
    p = np.asarray(mundo, dtype=float)
    img = np.asarray(imagen_px, dtype=float)
    tam = float(np.linalg.norm(p[9] - p[0])) or 1e-6

    flex_dedo, flex_mcp, ext = {}, {}, {}
    for nombre, (mcp, pip, dip, punta) in DEDOS.items():
        f_mcp = _angulo(p[mcp] - p[0], p[pip] - p[mcp])
        f_pip = _angulo(p[pip] - p[mcp], p[dip] - p[pip])
        f_dip = _angulo(p[dip] - p[pip], p[punta] - p[dip])
        flex_mcp[nombre] = f_mcp
        flex_dedo[nombre] = f_pip + f_dip
        ext[nombre] = (f_pip + f_dip) < UMBRALES["dedo_recto_max"] and f_mcp < UMBRALES["mcp_recto_max"]

    # Sistema de coordenadas propio de la mano (no depende de si es izquierda o derecha)
    eje_lat = p[5] - p[17]          # del meñique al índice
    eje_alt = p[9] - p[0]           # de la muñeca a los nudillos

    def lat(i):
        return float(np.dot(p[i] - p[17], eje_lat) / np.dot(eje_lat, eje_lat))

    def alt(i):
        return float(np.dot(p[i] - p[0], eje_alt) / np.dot(eje_alt, eje_alt))

    r = Rasgos(
        flex_dedo=flex_dedo,
        flex_mcp=flex_mcp,
        extendido=ext,
        pulgar_fuera=False,
        pulgar_u=lat(4),
        pulgar_v=alt(4),
        puntas_v=(alt(8) + alt(12) + alt(16)) / 3,
        dir_mano=_direccion(img[9] - img[0]),
        dir_indice=_direccion(img[8] - img[5]),
        ang_pulgar_indice=_angulo(p[4] - p[2], p[8] - p[5]),
        cruzados=lat(8) < lat(12) - 0.05,
        sep_im=float(np.linalg.norm(p[8] - p[12]) / (np.linalg.norm(p[5] - p[9]) or 1e-6)),
        puntos=p,
        tam_mano=tam,
    )
    r.pulgar_fuera = (r.d(4, 5) > UMBRALES["pulgar_fuera"]
                      and r.pulgar_u > UMBRALES["pulgar_fuera_u"])
    return r


def clasificar(r: Rasgos):
    """Regresa (letra o None, explicación corta)."""
    e = r.extendido
    patron = tuple(int(e[n]) for n in NOMBRES)
    U = UMBRALES

    # --- Cuatro dedos rectos ---
    if patron == (1, 1, 1, 1):
        if r.pulgar_fuera:
            return None, "mano abierta (no es letra)"
        return "B", "4 dedos rectos juntos, pulgar recogido"

    # --- Medio, anular y meñique rectos ---
    if patron == (0, 1, 1, 1):
        if r.toca(4, 8, 1.3):
            return "F", "índice toca al pulgar, 3 dedos arriba"
        return None, "3 dedos (medio, anular, meñique)"

    # --- Índice, medio y anular ---
    if patron == (1, 1, 1, 0):
        if r.dir_indice == "abajo":
            return "M", "3 dedos hacia abajo"
        return "W", "3 dedos arriba separados"

    # --- Índice y medio ---
    if patron == (1, 1, 0, 0):
        if r.dir_indice == "abajo":
            return "N", "2 dedos hacia abajo"
        if r.cruzados:
            return "R", "índice y medio cruzados"
        if r.dir_indice == "lado":
            return "H", "2 dedos juntos de lado"
        if (r.d(4, 10) < 0.35 or r.d(4, 11) < 0.35) and r.sep_im > U["separacion_v"]:
            return "P", "pulgar entre índice y medio"
        if r.sep_im > U["separacion_v"]:
            return "V", "2 dedos separados"
        return "U", "2 dedos juntos"

    # --- Solo índice ---
    if patron == (1, 0, 0, 0):
        if r.pulgar_fuera and r.ang_pulgar_indice > U["angulo_l"] and r.dir_indice == "arriba":
            return "L", "índice arriba + pulgar a un lado"
        if r.dir_indice == "lado":
            return "G", "índice apuntando de lado"
        return "D", "índice arriba, demás dedos con el pulgar"

    # --- Solo meñique ---
    if patron == (0, 0, 0, 1):
        if r.pulgar_fuera:
            return "Y", "pulgar y meñique"
        return "I", "solo meñique"

    # --- Ningún dedo recto ---
    if patron == (0, 0, 0, 0):
        if r.toca(4, 8) and r.puntas_v > U["puntas_altas"] - 0.10:
            return "O", "puntas juntas formando círculo"
        if r.puntas_v > U["puntas_altas"]:
            return "C", "mano curva en forma de C"
        # familia del puño: la posición del pulgar decide
        if r.pulgar_u > U["pulgar_lado_a"]:
            return "A", "puño, pulgar al costado"
        if r.pulgar_u > U["pulgar_t"] and r.d(4, 6) < 0.40:
            return "T", "pulgar entre índice y medio"
        d_puntas = (r.d(4, 8) + r.d(4, 12) + r.d(4, 16)) / 3
        d_pips = (r.d(4, 10) + r.d(4, 14)) / 2
        if d_puntas < d_pips:
            return "E", "puntas apoyadas sobre el pulgar"
        return "S", "puño, pulgar cruzado al frente"

    return None, f"combinación {patron} sin letra"


# ============================================================================
# Características para el modelo (deben ser idénticas a las del entrenamiento)
# ============================================================================
VERSION = 1

PARES_DISTANCIA = ((4, 8), (4, 12), (4, 16), (4, 20), (8, 12), (12, 16), (16, 20),
                   (4, 5), (4, 6), (4, 10), (4, 14), (8, 5), (12, 9))
ESPEJO_MUNDO = np.array([-1.0, 1.0, 1.0])
ESPEJO_IMAGEN = np.array([-1.0, 1.0])


def caracteristicas(mundo, puntos_px) -> np.ndarray:
    mundo = np.asarray(mundo, dtype=float)
    puntos_px = np.asarray(puntos_px, dtype=float)

    tam_mundo = float(np.linalg.norm(mundo[9] - mundo[0])) or 1e-6
    tam_imagen = float(np.linalg.norm(puntos_px[9] - puntos_px[0])) or 1e-6
    forma_3d = (mundo - mundo[0]) / tam_mundo
    forma_2d = (puntos_px - puntos_px[0]) / tam_imagen

    r = calcular_rasgos(mundo, puntos_px)
    rasgos = [r.flex_dedo[n] / 180 for n in NOMBRES]
    rasgos += [r.flex_mcp[n] / 180 for n in NOMBRES]
    rasgos += [r.pulgar_u, r.pulgar_v, r.puntas_v, r.ang_pulgar_indice / 180, r.sep_im,
               float(r.cruzados), float(r.pulgar_fuera)]
    rasgos += [r.d(a, b) for a, b in PARES_DISTANCIA]

    return np.concatenate([forma_3d.ravel(), forma_2d.ravel(), np.asarray(rasgos, dtype=float)])


def espejar(mundo, puntos_px):
    return np.asarray(mundo) * ESPEJO_MUNDO, np.asarray(puntos_px) * ESPEJO_IMAGEN


# ============================================================================
# Cámara, MediaPipe y dibujo en pantalla
# ============================================================================
CARPETA = os.path.dirname(os.path.abspath(__file__))
MODELO = os.path.join(CARPETA, "hand_landmarker.task")
MODELO_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
              "hand_landmarker/float16/latest/hand_landmarker.task")

CONEXIONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
              (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
              (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


class RastreadorMano:
    def __init__(self):
        self.modo = None
        try:
            self._iniciar_tasks()
        except Exception as error:
            if hasattr(mp, "solutions"):
                print(f"[aviso] API Tasks no disponible ({error}); usando mp.solutions")
                self._hands = mp.solutions.hands.Hands(
                    static_image_mode=False, max_num_hands=1, model_complexity=1,
                    min_detection_confidence=0.6, min_tracking_confidence=0.5)
                self.modo = "solutions"
            else:
                raise

    def _iniciar_tasks(self):
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        if not os.path.exists(MODELO):
            print("Descargando el modelo de manos de MediaPipe (≈8 MB, solo la primera vez)...")
            temporal = MODELO + ".part"
            urllib.request.urlretrieve(MODELO_URL, temporal)
            os.replace(temporal, MODELO)

        with open(MODELO, "rb") as archivo:
            modelo_bytes = archivo.read()

        opciones = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_buffer=modelo_bytes),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6,
            min_tracking_confidence=0.5,
        )
        self._detector = vision.HandLandmarker.create_from_options(opciones)
        self._t0 = time.monotonic()
        self._ultimo_ts = -1
        self.modo = "tasks"

    def procesar(self, frame_bgr):
        alto, ancho = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        if self.modo == "tasks":
            ts = int((time.monotonic() - self._t0) * 1000)
            ts = max(ts, self._ultimo_ts + 1)
            self._ultimo_ts = ts
            imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = self._detector.detect_for_video(imagen, ts)
            if not res.hand_landmarks:
                return None
            lm_img = res.hand_landmarks[0]
            lm_mundo = res.hand_world_landmarks[0] if res.hand_world_landmarks else None
        else:
            rgb.flags.writeable = False
            res = self._hands.process(rgb)
            if not res.multi_hand_landmarks:
                return None
            lm_img = res.multi_hand_landmarks[0].landmark
            lm_mundo = (res.multi_hand_world_landmarks[0].landmark
                        if res.multi_hand_world_landmarks else None)

        puntos = np.array([[l.x * ancho, l.y * alto] for l in lm_img], dtype=float)
        if lm_mundo is not None:
            mundo = np.array([[l.x, l.y, l.z] for l in lm_mundo], dtype=float)
        else:
            mundo = np.array([[l.x * ancho, l.y * alto, l.z * ancho] for l in lm_img], dtype=float)
        return puntos, mundo

    def cerrar(self):
        if self.modo == "tasks":
            self._detector.close()
        elif self.modo == "solutions":
            self._hands.close()


_fuentes = {}


def _fuente(tam):
    if tam not in _fuentes:
        for nombre in ("arialbd.ttf", "arial.ttf", "segoeui.ttf", "DejaVuSans-Bold.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                       "/System/Library/Fonts/Supplemental/Arial.ttf"):
            try:
                _fuentes[tam] = ImageFont.truetype(nombre, tam)
                break
            except OSError:
                continue
        else:
            _fuentes[tam] = ImageFont.load_default()
    return _fuentes[tam]


def escribir(frame, textos):
    if not textos:
        return
    if Image is None:
        for texto, (x, y), tam, color in textos:
            texto = texto.replace("Ñ", "N~").replace("ñ", "n~")
            cv2.putText(frame, texto, (x, y + tam), cv2.FONT_HERSHEY_SIMPLEX,
                        tam / 32, color, max(1, tam // 16), cv2.LINE_AA)
        return
    lienzo = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    dibujo = ImageDraw.Draw(lienzo)
    for texto, (x, y), tam, color in textos:
        dibujo.text((x, y), texto, font=_fuente(tam), fill=(color[2], color[1], color[0]))
    frame[:] = cv2.cvtColor(np.asarray(lienzo), cv2.COLOR_RGB2BGR)


def caja(frame, x1, y1, x2, y2, alfa=0.55):
    sub = frame[y1:y2, x1:x2]
    frame[y1:y2, x1:x2] = cv2.addWeighted(sub, 1 - alfa, np.zeros_like(sub), alfa, 0)


def dibujar_mano(frame, puntos):
    for a, b in CONEXIONES:
        cv2.line(frame, tuple(puntos[a].astype(int)), tuple(puntos[b].astype(int)),
                 (255, 255, 255), 2, cv2.LINE_AA)
    for i, (x, y) in enumerate(puntos.astype(int)):
        color = (0, 200, 255) if i in (4, 8, 12, 16, 20) else (0, 160, 0)
        cv2.circle(frame, (x, y), 5, color, -1, cv2.LINE_AA)


def abrir_camara(indice, ancho, alto):
    cap = cv2.VideoCapture(indice, cv2.CAP_DSHOW) if sys.platform.startswith("win") else None
    if cap is None or not cap.isOpened():
        cap = cv2.VideoCapture(indice)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
    return cap


# ============================================================================
# Lector de letras (modelo o reglas), confirmación y sílabas
# ============================================================================
VOCALES = ("A", "E", "I", "O", "U")
CONSONANTES = tuple(letra for letra in LETRAS_ESTATICAS if letra not in VOCALES)

RUTA_MODELO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelo_lsm.joblib")
CONFIANZA_MINIMA = 0.6

UMBRAL_CURVATURA_E = 110
DEDOS_CURVATURA = ("indice", "medio", "anular")


@dataclass
class Lectura:
    letra: str | None
    razon: str
    puntos: np.ndarray | None
    curvatura: float | None = None
    confianza: float | None = None


class ClasificadorModelo:
    def __init__(self, ruta: str = RUTA_MODELO):
        import joblib

        datos = joblib.load(ruta)
        if datos["version"] != VERSION:
            raise ValueError(f"el modelo es de la versión {datos['version']} de características, "
                             f"se esperaba la {VERSION}; vuelve a entrenar el modelo")
        self.modelo = datos["modelo"]
        self.precision = datos["precision_prueba"]

    def predecir(self, mundo, puntos) -> tuple[str, float]:
        probabilidades = self.modelo.predict_proba(caracteristicas(mundo, puntos)[None, :])[0]
        mejor = int(np.argmax(probabilidades))
        return str(self.modelo.classes_[mejor]), float(probabilidades[mejor])


def cargar_modelo():
    if not os.path.exists(RUTA_MODELO):
        return None
    try:
        return ClasificadorModelo()
    except Exception as error:  # noqa: BLE001
        print(f"[aviso] no pude cargar el modelo ({error}); uso las reglas")
        return None


def curvatura(rasgos) -> float:
    flex_dedos = np.mean([rasgos.flex_dedo[d] for d in DEDOS_CURVATURA])
    flex_nudillos = np.mean([rasgos.flex_mcp[d] for d in DEDOS_CURVATURA])
    return float(flex_dedos - flex_nudillos)


def ajustar_letra(letra, razon, valor_curvatura):
    if letra == "O" and valor_curvatura > UMBRAL_CURVATURA_E:
        return "E", "dedos doblados sobre el pulgar"
    return letra, razon


class LectorLSM:
    def __init__(self, usar_modelo: bool = True):
        self._rastreador = RastreadorMano()
        self._modelo = cargar_modelo() if usar_modelo else None

    @property
    def modo(self) -> str:
        if self._modelo:
            return f"{self._rastreador.modo}, modelo entrenado ({100 * self._modelo.precision:.1f} % en prueba)"
        return f"{self._rastreador.modo}, reglas"

    def leer(self, frame_bgr) -> Lectura:
        resultado = self._rastreador.procesar(frame_bgr)
        if resultado is None:
            return Lectura(None, "muestra una mano a la cámara", None)
        puntos, mundo = resultado
        if self._modelo:
            letra, confianza = self._modelo.predecir(mundo, puntos)
            if confianza < CONFIANZA_MINIMA:
                return Lectura(None, f"no estoy seguro (¿{letra}? {confianza:.0%})", puntos,
                               confianza=confianza)
            return Lectura(letra, f"modelo: {confianza:.0%} seguro", puntos, confianza=confianza)
        rasgos = calcular_rasgos(mundo, puntos)
        valor = curvatura(rasgos)
        letra, razon = ajustar_letra(*clasificar(rasgos), valor)
        return Lectura(letra, razon, puntos, valor)

    def cerrar(self):
        self._rastreador.cerrar()


class ConfirmadorLetra:
    def __init__(self, frames: int = 6, tolerancia: int = 2, permitidas=None):
        self.frames = frames
        self.tolerancia = tolerancia
        self.permitidas = set(permitidas) if permitidas is not None else None
        self.reiniciar()

    def reiniciar(self):
        self.candidata = None
        self.validos = 0
        self.fallos = 0
        self.ultima = None

    def actualizar(self, letra: str | None) -> str | None:
        if self.permitidas is not None and letra not in self.permitidas:
            letra = None
        if letra is not None and letra == self.candidata:
            self.validos += 1
            self.fallos = 0
        elif self.candidata is None:
            self.candidata = letra
            self.validos = 1 if letra else 0
        else:
            self.fallos += 1
            if self.fallos > self.tolerancia:
                self.candidata = letra
                self.validos = 1 if letra else 0
                self.fallos = 0
                self.ultima = None
        if self.candidata and self.candidata != self.ultima and self.validos >= self.frames:
            self.ultima = self.candidata
            return self.candidata
        return None

    @property
    def progreso(self) -> float:
        if not self.candidata or self.candidata == self.ultima:
            return 0.0
        return min(1.0, self.validos / self.frames)


class ArmadorSilabas:
    def __init__(self, espera_max: float = 3.0):
        self.espera_max = espera_max
        self.consonante = None
        self.desde = 0.0

    def agregar(self, letra: str, ahora: float) -> str | None:
        self.caducar(ahora)
        if letra in CONSONANTES:
            self.consonante, self.desde = letra, ahora
            return None
        if letra in VOCALES:
            silaba = (self.consonante or "") + letra
            self.consonante = None
            return silaba
        return None

    def caducar(self, ahora: float):
        if self.consonante and ahora - self.desde > self.espera_max:
            self.consonante = None

    def tiempo_restante(self, ahora: float) -> float:
        if not self.consonante:
            return 0.0
        return max(0.0, 1.0 - (ahora - self.desde) / self.espera_max)

    def limpiar(self):
        self.consonante = None
