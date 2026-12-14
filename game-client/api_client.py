"""
Cliente HTTP simple para enviar puntuaciones al backend de Free LSM Style.
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import requests


class APIClient:
    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url or os.getenv("API_BASE_URL", "http://localhost:8000")

    def enviar_puntuacion(self, email: str, nivel: str, puntuacion: int) -> Dict[str, Any]:
        url = f"{self.base_url}/puntuaciones"
        payload = {
            "email": email,
            "nivel": nivel,
            "puntuacion": puntuacion,
        }
        try:
            respuesta = requests.post(url, json=payload, timeout=5)
            respuesta.raise_for_status()
            return respuesta.json()
        except requests.RequestException as error:
            print(f"No se pudo enviar la puntuación: {error}")
            return {"error": str(error)}

    def obtener_ranking(self, limite: int = 10) -> Dict[str, Any]:
        url = f"{self.base_url}/ranking"
        params = {"limite": limite}
        try:
            respuesta = requests.get(url, params=params, timeout=5)
            respuesta.raise_for_status()
            return respuesta.json()
        except requests.RequestException as error:
            print(f"No se pudo obtener el ranking: {error}")
            return {"error": str(error)}