from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, status

from app.aws import new_avatar_key, public_object_url, s3_client, s3_presign_client
from app.config import get_settings
from app.models.avatar import AvatarConfirmResponse, AvatarPresignRequest, AvatarPresignResponse
from app.security import CurrentUser, get_current_user
from app.services import users

router = APIRouter(prefix="/avatar", tags=["avatar"])

UPLOAD_URL_EXPIRES_S = 300
MAX_AVATAR_BYTES = 2 * 1024 * 1024  # 2 MB


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail=detail)


@router.post("/presign", response_model=AvatarPresignResponse)
def presign(
    body: AvatarPresignRequest, user: CurrentUser = Depends(get_current_user)
) -> AvatarPresignResponse:
    """Firma un PUT a S3. avatar_url no se guarda hasta POST /avatar/confirm."""
    key = new_avatar_key(user.user_id, body.content_type)
    try:
        users.set_pending_avatar_key(user.email, key)
    except users.UserNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    upload_url = s3_presign_client().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": get_settings().avatars_bucket,
            "Key": key,
            # El navegador tiene que mandar este mismo Content-Type en el PUT.
            "ContentType": body.content_type,
        },
        ExpiresIn=UPLOAD_URL_EXPIRES_S,
    )
    return AvatarPresignResponse(upload_url=upload_url, avatar_url=public_object_url(key))


@router.post("/confirm", response_model=AvatarConfirmResponse)
def confirm(user: CurrentUser = Depends(get_current_user)) -> AvatarConfirmResponse:
    """Verifica que la última subida exista en S3 y no pase de 2 MB, y la guarda como avatar."""
    profile = users.get_by_email(user.email)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    key = profile.get("pending_avatar_key")
    if not key:
        raise _bad_request("No hay una subida de avatar pendiente: pedí /avatar/presign primero")

    bucket = get_settings().avatars_bucket
    s3 = s3_client()
    try:
        size = s3.head_object(Bucket=bucket, Key=key)["ContentLength"]
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            raise _bad_request("No se encontró la imagen subida") from e
        raise

    if size > MAX_AVATAR_BYTES:
        s3.delete_object(Bucket=bucket, Key=key)
        users.discard_pending_avatar(user.email, key)
        raise _bad_request("La imagen supera el máximo de 2 MB")

    avatar_url = public_object_url(key)
    try:
        users.confirm_avatar(user.email, key, avatar_url)
    except users.PendingAvatarChanged:
        raise _bad_request("Hay una subida más reciente: confirmá esa")
    return AvatarConfirmResponse(avatar_url=avatar_url)
