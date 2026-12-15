from fastapi import APIRouter, Depends

from app.lsm.clasificador import CONFIANZA_MINIMA, get_clasificador
from app.models.lsm import LsmPredictRequest, LsmPredictResponse
from app.security import CurrentUser, get_current_user

router = APIRouter(prefix="/lsm", tags=["lsm"])


@router.post("/predict", response_model=LsmPredictResponse)
def predict(
    body: LsmPredictRequest, _: CurrentUser = Depends(get_current_user)
) -> LsmPredictResponse:
    letra, confianza = get_clasificador().predecir(body.mundo, body.puntos)
    return LsmPredictResponse(
        letra=letra if confianza >= CONFIANZA_MINIMA else None,
        confianza=round(confianza, 4),
    )
