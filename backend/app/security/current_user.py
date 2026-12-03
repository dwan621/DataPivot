import uuid
from typing import Annotated

import jwt as pyjwt
from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.security.jwt import decode_token

_bearer = HTTPBearer(auto_error=False)
DbDep = Annotated[Session, Depends(get_db)]


def _unauthorized(message: str) -> ApiError:
    return ApiError("unauthorized", message, status_code=status.HTTP_401_UNAUTHORIZED)


def load_user(db: Session, subject: str) -> User:
    try:
        user_id = uuid.UUID(subject)
    except ValueError as exc:
        raise _unauthorized("无效的令牌主体") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("用户不存在或已禁用")
    return user


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: DbDep,
    request: Request,
) -> User:
    if credentials is None:
        raise _unauthorized("缺少访问令牌")
    try:
        payload = decode_token(credentials.credentials, "access")
    except pyjwt.InvalidTokenError as exc:
        raise _unauthorized("无效或过期的访问令牌") from exc
    request.state.token_payload = payload
    return load_user(db, payload.sub)


CurrentUser = Annotated[User, Depends(get_current_user)]
