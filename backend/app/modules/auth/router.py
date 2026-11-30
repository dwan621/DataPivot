import uuid
from typing import Annotated

import jwt as pyjwt
from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.modules.auth.schemas import (
    LoginRequest,
    MeResponse,
    RefreshRequest,
    TokenResponse,
)
from app.modules.auth.service import authenticate, issue_tokens, roles_and_permissions
from app.security.jwt import decode_token

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)

DbDep = Annotated[Session, Depends(get_db)]


def _unauthorized(message: str) -> ApiError:
    return ApiError("unauthorized", message, status_code=status.HTTP_401_UNAUTHORIZED)


def _load_user(db: Session, subject: str) -> User:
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
) -> User:
    if credentials is None:
        raise _unauthorized("缺少访问令牌")
    try:
        payload = decode_token(credentials.credentials, "access")
    except pyjwt.InvalidTokenError as exc:
        raise _unauthorized("无效或过期的访问令牌") from exc
    return _load_user(db, payload.sub)


CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbDep) -> TokenResponse:
    user = authenticate(db, payload.username, payload.password)
    if user is None:
        raise _unauthorized("用户名或密码错误")
    return issue_tokens(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: DbDep) -> TokenResponse:
    try:
        token_payload = decode_token(payload.refresh_token, "refresh")
    except pyjwt.InvalidTokenError as exc:
        raise _unauthorized("无效或过期的刷新令牌") from exc
    user = _load_user(db, token_payload.sub)
    return issue_tokens(user)


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser) -> MeResponse:
    roles, permissions = roles_and_permissions(user)
    return MeResponse(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        roles=roles,
        permissions=permissions,
    )
