from pydantic import BaseModel


class DictionaryEntry(BaseModel):
    id: str
    nivel: int
    tipo: str
    pista: str
