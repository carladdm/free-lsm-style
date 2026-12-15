import json
from pathlib import Path

import pytest

from app.lsm import clasificador

CASOS = json.loads((Path(__file__).parent / "data" / "lsm_casos.json").read_text())["casos"]
REGLAS_JUEGO = Path(__file__).resolve().parents[2] / "game-client" / "reglas_lsm.py"
RASGOS = Path(__file__).resolve().parents[1] / "app" / "lsm" / "rasgos.py"


def _predict(client, headers, body):
    return client.post("/lsm/predict", json=body, headers=headers)


@pytest.mark.parametrize("caso", CASOS, ids=[c["esperado"]["letra"] for c in CASOS])
def test_predice_igual_que_el_juego(client, auth_headers, caso):
    r = _predict(client, auth_headers, {"mundo": caso["mundo"], "puntos": caso["puntos"]})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"letra", "confianza"}
    assert body["letra"] == caso["esperado"]["letra"]
    assert body["confianza"] == pytest.approx(caso["esperado"]["confianza"], abs=1e-4)


def test_confianza_baja_no_da_letra(client, auth_headers, monkeypatch):
    class Dudoso:
        def predecir(self, mundo, puntos):
            return "A", 0.55

    monkeypatch.setattr("app.routers.lsm.get_clasificador", lambda: Dudoso())
    caso = CASOS[0]
    r = _predict(client, auth_headers, {"mundo": caso["mundo"], "puntos": caso["puntos"]})
    assert r.json() == {"letra": None, "confianza": 0.55}


def test_sin_token_401(client):
    caso = CASOS[0]
    assert _predict(client, {}, {"mundo": caso["mundo"], "puntos": caso["puntos"]}).status_code == 401


@pytest.mark.parametrize(
    "cambio, campo",
    [
        ({"mundo": [[0, 0, 0]] * 20}, "mundo"),
        ({"puntos": [[0, 0]] * 22}, "puntos"),
        ({"mundo": [[0, 0]] * 21}, "mundo"),
        ({"puntos": [["x", 0]] * 21}, "puntos"),
    ],
)
def test_datos_invalidos_400(client, auth_headers, cambio, campo):
    caso = CASOS[0]
    body = {"mundo": caso["mundo"], "puntos": caso["puntos"], **cambio}
    r = _predict(client, auth_headers, body)
    assert r.status_code == 400
    assert campo in r.json()["detail"]


def test_modelo_de_otra_version_falla(tmp_path, monkeypatch):
    import joblib

    datos = joblib.load(clasificador.MODEL_PATH)
    datos["version"] = 999
    ruta = tmp_path / "modelo.joblib"
    joblib.dump(datos, ruta)
    with pytest.raises(ValueError):
        clasificador.Clasificador(ruta)


@pytest.mark.skipif(not REGLAS_JUEGO.exists(), reason="game-client/ no está en este checkout")
def test_rasgos_sincronizados_con_el_juego():
    """app/lsm/rasgos.py es copia del bloque de reglas geométricas de reglas_lsm.py."""
    juego = REGLAS_JUEGO.read_text(encoding="utf-8")
    copia = RASGOS.read_text(encoding="utf-8")
    bloque = copia[copia.index("# ====") :].strip()
    assert bloque in juego, "reglas_lsm.py cambió: volver a copiar el bloque en app/lsm/rasgos.py"
