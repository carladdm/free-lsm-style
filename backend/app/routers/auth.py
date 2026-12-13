from fastapi import APIRouter, HTTPException, status

from app.repositories import users
from app.schemas import RegisterRequest, RegisterResponse
from app.security import hash_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=RegisterResponse)
def register(body: RegisterRequest) -> RegisterResponse:
    try:
        user_id = users.create_user(body.name, body.email, hash_password(body.password))
    except users.EmailAlreadyExists:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El email ya está registrado")
    return RegisterResponse(user_id=user_id)
