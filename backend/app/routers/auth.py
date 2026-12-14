from fastapi import APIRouter, HTTPException, status

from app.services import users
from app.models.auth import LoginRequest, LoginResponse, RegisterRequest, RegisterResponse, UserOut
from app.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# Hash fijo para comparar cuando el email no existe: el login tarda lo mismo
# y no revela qué emails están registrados.
_DUMMY_HASH = hash_password("dummy-password-no-usar")


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=RegisterResponse)
def register(body: RegisterRequest) -> RegisterResponse:
    try:
        user_id = users.create_user(body.name, body.email, hash_password(body.password))
    except users.EmailAlreadyExists:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El email ya está registrado")
    return RegisterResponse(user_id=user_id)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest) -> LoginResponse:
    user = users.get_by_email(body.email)
    password_ok = verify_password(body.password, user["password_hash"] if user else _DUMMY_HASH)
    if not user or not password_ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Email o contraseña incorrectos")

    token = create_token(user["user_id"], user["email"], user["name"])
    return LoginResponse(
        token=token,
        user=UserOut(
            user_id=user["user_id"],
            name=user["name"],
            avatar_url=user.get("avatar_url") or "",
        ),
    )
