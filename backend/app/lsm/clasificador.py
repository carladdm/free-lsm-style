"""Clasificador de letras LSM con el modelo entrenado del juego (modelo_lsm.joblib)."""

from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from app.lsm.rasgos import VERSION, caracteristicas

MODEL_PATH = Path(__file__).resolve().parent.parent / "data" / "modelo_lsm.joblib"

# Igual que el juego (reglas_lsm.CONFIANZA_MINIMA): por debajo, no se da una letra.
CONFIANZA_MINIMA = 0.6


class Clasificador:
    def __init__(self, path: Path = MODEL_PATH):
        datos = joblib.load(path)
        if datos["version"] != VERSION:
            raise ValueError(
                f"el modelo es de la versión {datos['version']} de características, "
                f"se esperaba la {VERSION}"
            )
        self.modelo = datos["modelo"]

    def predecir(self, mundo, puntos) -> tuple[str, float]:
        """Letra más probable y su probabilidad, como ClasificadorModelo.predecir del juego."""
        prob = self.modelo.predict_proba(caracteristicas(mundo, puntos)[None, :])[0]
        mejor = int(np.argmax(prob))
        return str(self.modelo.classes_[mejor]), float(prob[mejor])


@lru_cache
def get_clasificador() -> Clasificador:
    return Clasificador()
