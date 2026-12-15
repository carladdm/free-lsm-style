"""Niveles, puntaje y estabilización de lsm_adapter.py (sin cámara)."""
import pytest

from lsm_adapter import (BEATS_CUENTA, BEATS_INTRO_FILA, NIVELES, AdaptadorNivel, Cancion,
                         cuadros_para_fijar, tiempo_fijar_seg)

NIVEL_1, NIVEL_2 = NIVELES


# ---- canción: turnos, juicios y puntaje -------------------------------------
def test_niveles_vocales_y_silabas():
    assert NIVEL_1.filas[0] == ("A", "E", "I", "O", "U")
    assert NIVEL_2.filas[0] == ("MA", "ME", "MI", "MO", "MU")
    assert len(Cancion(NIVEL_1).objetivos) == 20
    assert len(Cancion(NIVEL_2).objetivos) == 25


def test_primer_turno_despues_de_cuenta_e_intro():
    c = Cancion(NIVEL_1)
    primero = c.objetivos[0]
    assert primero.inicio == BEATS_CUENTA + BEATS_INTRO_FILA
    assert primero.fin - primero.inicio == NIVEL_1.beats_por_objetivo


def test_eventos_fila_turno_y_fallo():
    c = Cancion(NIVEL_1)
    assert [e.tipo for e in c.actualizar(4.0)] == ["fila"]
    assert [e.tipo for e in c.actualizar(8.0)] == ["turno"]
    # el turno 0 se acaba sin acierto: fallo, y empieza el siguiente
    assert [e.tipo for e in c.actualizar(12.0)] == ["fallo", "turno"]
    assert c.juicios[0] == "fallo"


def test_perfecto_en_la_primera_mitad_y_bien_despues():
    c = Cancion(NIVEL_1)
    c.actualizar(8.0)
    assert c.acertar(8.5).juicio == "perfecto"
    c.actualizar(12.0)
    assert c.acertar(15.0).juicio == "bien"


def test_no_se_acierta_dos_veces_el_mismo_turno():
    c = Cancion(NIVEL_1)
    c.actualizar(8.0)
    assert c.acertar(8.2) is not None
    assert c.acertar(9.0) is None


def test_fuera_de_turno_no_cuenta():
    c = Cancion(NIVEL_1)
    assert c.acertar(2.0) is None        # durante la cuenta regresiva


def test_combo_sube_el_multiplicador_y_el_fallo_lo_reinicia():
    c = Cancion(NIVEL_1)
    for o in c.objetivos[:5]:
        c.actualizar(o.inicio)
        ultimo = c.acertar(o.inicio + 0.1)
    assert ultimo.combo == 5 and ultimo.multiplicador == 2
    c.actualizar(c.objetivos[5].fin)     # deja pasar el turno 5
    assert c.combo == 0 and c.multiplicador == 1


def test_nivel_perfecto_da_s():
    c = Cancion(NIVEL_1)
    for o in c.objetivos:
        c.actualizar(o.inicio)
        c.acertar(o.inicio + 0.1)
    eventos = c.actualizar(c.beat_final)
    assert eventos[-1].tipo == "fin"
    assert (c.puntaje, c.combo_maximo, c.calificacion) == (2650, 20, "S")


def test_sin_aciertos_da_d():
    c = Cancion(NIVEL_2)
    c.actualizar(c.beat_final)
    assert c.conteo() == {"perfecto": 0, "bien": 0, "fallo": 25}
    assert c.calificacion == "D"


# ---- TIEMPO_FIJAR_SEG -------------------------------------------------------
def test_tiempo_fijar_por_defecto_es_modo_juego(monkeypatch):
    monkeypatch.delenv("TIEMPO_FIJAR_SEG", raising=False)
    assert tiempo_fijar_seg() == 0.25
    assert cuadros_para_fijar(15) == 4


@pytest.mark.parametrize("valor, esperado", [("0.4", 0.4), ("5", 1.0), ("0", 0.1), ("abc", 0.25)])
def test_tiempo_fijar_desde_variable_de_entorno(monkeypatch, valor, esperado):
    monkeypatch.setenv("TIEMPO_FIJAR_SEG", valor)
    assert tiempo_fijar_seg() == esperado


def test_cuadros_para_fijar_tiene_limites(monkeypatch):
    monkeypatch.delenv("TIEMPO_FIJAR_SEG", raising=False)
    assert cuadros_para_fijar(5) == 3      # mínimo 3 cuadros
    assert cuadros_para_fijar(60) == 8     # máximo 8
    assert cuadros_para_fijar(0) == 4      # sin dato de la cámara: supone 15 cps


# ---- estabilización: AdaptadorNivel -----------------------------------------
def sostener(adaptador, letra, objetivo, beat, cuadros=8):
    resultados = []
    for k in range(cuadros):
        r = adaptador.leer(letra, objetivo, beat, 100.0 + beat + 0.07 * k)
        if r:
            resultados.append(r)
    return resultados


def test_una_letra_cuenta_solo_si_se_sostiene():
    ad = AdaptadorNivel(NIVEL_1)
    ad.nuevo_turno("", 8.0, 15)              # 4 cuadros
    assert sostener(ad, "A", "A", 8.1, cuadros=3) == []
    assert [r.tipo for r in sostener(ad, "A", "A", 8.2, cuadros=2)] == ["acierto"]


def test_nivel_1_vocal_equivocada():
    ad = AdaptadorNivel(NIVEL_1)
    ad.nuevo_turno("", 8.0, 15)
    (r,) = sostener(ad, "O", "E", 8.1)
    assert r.tipo == "error" and "busca la E" in r.mensaje


def test_se_ignora_un_beat_la_sena_del_turno_anterior():
    ad = AdaptadorNivel(NIVEL_1)
    ad.nuevo_turno("A", 12.0, 15)
    assert sostener(ad, "A", "E", 12.3) == []


def test_sin_turno_abierto_no_hay_resultado():
    ad = AdaptadorNivel(NIVEL_1)
    ad.nuevo_turno("", 8.0, 15)
    assert sostener(ad, "E", None, 8.1) == []


def test_nivel_2_consonante_y_luego_vocal():
    ad = AdaptadorNivel(NIVEL_2)
    ad.nuevo_turno("", 8.0, 15)
    assert [r.tipo for r in sostener(ad, "M", "MA", 8.1)] == ["consonante"]
    assert ad.consonante == "M" and ad.consonante_ok
    assert [r.tipo for r in sostener(ad, "A", "MA", 8.6)] == ["acierto"]
    assert ad.consonante is None


@pytest.mark.parametrize("letra, mensaje", [("P", "empieza con la M"), ("E", "Primero la M")])
def test_nivel_2_errores(letra, mensaje):
    ad = AdaptadorNivel(NIVEL_2)
    ad.nuevo_turno("", 8.0, 15)
    (r,) = sostener(ad, letra, "ME", 8.2)
    assert r.tipo == "error" and mensaje in r.mensaje


def test_nivel_2_silaba_equivocada():
    ad = AdaptadorNivel(NIVEL_2)
    ad.nuevo_turno("", 8.0, 15)
    sostener(ad, "M", "ME", 8.1)
    (r,) = sostener(ad, "I", "ME", 8.5)
    assert r.tipo == "error" and "Hiciste MI" in r.mensaje


def test_reiniciar_olvida_la_consonante():
    ad = AdaptadorNivel(NIVEL_2)
    ad.nuevo_turno("", 8.0, 15)
    sostener(ad, "M", "MA", 8.1)
    ad.reiniciar()
    assert ad.consonante is None and not ad.consonante_ok
