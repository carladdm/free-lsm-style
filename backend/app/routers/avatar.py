from fastapi import APIRouter, Depends, HTTPException, status

from app.aws import new_avatar_key, public_object_url, s3_presign_client
from app.config import get_settings
from app.services import users
from app.models.avatar import AvatarPresignRequest, AvatarPresignResponse
from app.security import CurrentUser, get_current_user

router = APIRouter(prefix="/avatar", tags=["avatar"])

UPLOAD_URL_EXPIRES_S = 300


@router.post("/presign", response_model=AvatarPresignResponse)
def presign(
    body: AvatarPresignRequest, user: CurrentUser = Depends(get_current_user)
) -> AvatarPresignResponse:
    key = new_avatar_key(user.user_id, body.content_type)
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
    avatar_url = public_object_url(key)

    try:
        users.set_avatar_url(user.email, avatar_url)
    except users.UserNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    return AvatarPresignResponse(upload_url=upload_url, avatar_url=avatar_url)
