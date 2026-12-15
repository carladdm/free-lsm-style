"""
Integración main.py <-> lsm_adapter.py: el juego arranca con el MotorLSM del adaptador y
la partida usa AdaptadorNivel + Cancion para jugar un nivel completo.

La cámara se reemplaza por un motor falso que "ve" la letra que le indica la prueba, y el
reloj de la música se controla a mano para no esperar el minuto que dura el nivel.
"""
import numpy as np
import pytest

import lsm_adapter
from reglas_lsm import Lectura


class Reloj:
    t = 1000.0

    def perf_counter(self):
        return self.t

    def monotonic(self):
        return self.t


class MotorFalso:
    CARGANDO, LISTO, ERROR = lsm_adapter.MotorLSM.CARGANDO, lsm_adapter.MotorLSM.LISTO, lsm_adapter.MotorLSM.ERROR
    APAGADA, ABRIENDO, ACTIVA, FALLO = (lsm_adapter.MotorLSM.APAGADA, lsm_adapter.MotorLSM.ABRIENDO,
                                        lsm_adapter.MotorLSM.ACTIVA, lsm_adapter.MotorLSM.FALLO)

    def __init__(self, proporcion):
        self.estado, self.camara, self.error = self.LISTO, self.APAGADA, ""
        self.cuadros_por_segundo = 15.0
        self.letra = None
        self._n = 0
        self._imagen = np.full((278, 436, 3), 60, np.uint8)

    def start(self): pass
    def detener(self): pass
    def join(self, timeout=None): pass
    def usar_camara(self, indice): self.camara = self.ACTIVA
    def apagar_camara(self): self.camara = self.APAGADA

    @property
    def cuadro(self):
        if self.camara != self.ACTIVA:
            return None
        self._n += 1
        return lsm_adapter.Cuadro(self._n, self._imagen, Lectura(self.letra, "prueba", np.zeros((21, 2))))


@pytest.fixture(scope="module")
def app():
    """Un solo juego para todas las pruebas: la ventana se crea una vez, como en el juego real."""
    import main
    from ui import audio
    reloj = Reloj()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(audio, "time", reloj)
        mp.setattr(main, "MotorLSM", MotorFalso)
        mp.setenv("API_BASE_URL", "http://127.0.0.1:9")
        mp.setenv("API_TIMEOUT_SEG", "0.5")
        aplicacion = main.App()
        aplicacion.reloj_prueba = reloj
        yield aplicacion


def pasos(app, n=1, dt=1 / 60):
    for _ in range(n):
        app.reloj_prueba.t += dt
        app._avanzar_fundido(dt)
        app.escena.actualizar(dt)
        app.escena.dibujar(app.pantalla)


def ir_a_beat(app, beat):
    audio = app.audio
    destino = audio._inicio + 0.05 + beat * 60 / audio.bpm
    while app.reloj_prueba.t < destino - 1e-6:
        pasos(app, 1, min(1 / 60, destino - app.reloj_prueba.t))


def test_main_usa_las_piezas_de_lsm_adapter():
    import main
    from ui import partida
    assert main.MotorLSM is lsm_adapter.MotorLSM
    assert partida.AdaptadorNivel is lsm_adapter.AdaptadorNivel
    assert partida.Cancion is lsm_adapter.Cancion


def test_el_juego_arranca_el_motor_al_abrir(app):
    assert isinstance(app.motor, MotorFalso)
    assert type(app.escena).__name__ == "EscenaMenu"


def test_nivel_1_completo_con_la_camara(app):
    from ui.partida import EscenaPartida
    app.motor.usar_camara(0)
    app.ir(EscenaPartida(app, 0))
    pasos(app, 90)                                  # fundido + cámara lista + 0.8 s
    partida = app.escena
    assert partida.estado == "jugando"

    for objetivo in partida.cancion.objetivos:
        ir_a_beat(app, objetivo.inicio + 0.05)
        app.motor.letra = objetivo.texto          # el jugador hace la seña
        pasos(app, 6)
        app.motor.letra = None
    assert set(partida.cancion.juicios.values()) == {"perfecto"}
    assert partida.cancion.puntaje == 2650
    assert partida.adaptador.confirmador.frames == lsm_adapter.cuadros_para_fijar(15)

    ir_a_beat(app, partida.cancion.beat_final + 0.1)
    pasos(app, 200)                                 # "¡Nivel completado!" y fundido
    resultados = app.escena
    assert type(resultados).__name__ == "EscenaResultados"
    assert resultados.duracion_s > 60
    assert resultados.envio is None                 # sin sesión no se manda nada


def test_nivel_2_consonante_y_vocal(app):
    from ui.partida import EscenaPartida
    app.motor.usar_camara(0)
    app.ir(EscenaPartida(app, 1))
    pasos(app, 90)
    partida = app.escena
    primero = partida.cancion.objetivos[0]          # MA
    ir_a_beat(app, primero.inicio + 0.05)
    app.motor.letra = "M"
    pasos(app, 6)
    assert partida.adaptador.consonante == "M"
    app.motor.letra = "A"
    pasos(app, 6)
    assert partida.cancion.juicios[0] == "perfecto"
