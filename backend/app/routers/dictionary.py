import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter

from app.models.dictionary import DictionaryEntry

router = APIRouter(tags=["dictionary"])

DICTIONARY_PATH = Path(__file__).resolve().parent.parent / "data" / "dictionary.json"


@lru_cache
def load_dictionary() -> list[DictionaryEntry]:
    """Lee y valida el JSON una sola vez (falla al arrancar si el archivo está mal)."""
    with DICTIONARY_PATH.open(encoding="utf-8") as f:
        return [DictionaryEntry(**e) for e in json.load(f)]


@router.get("/dictionary", response_model=list[DictionaryEntry])
def dictionary() -> list[DictionaryEntry]:
    return load_dictionary()
