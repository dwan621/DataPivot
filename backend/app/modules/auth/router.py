import jwt as pyjwt
from fastapi import APIRouter, status

from app.errors import ApiError
from app.modules.auth.schemas import (
    LoginRequest,
    MeResponse,
    RefreshRequest,
    TokenResponse,
)
from app.modules.auth.service import authenticate, issue_tokens, roles_and_permissions
from app.security.current_user import CurrentUser, DbDep, load_user
from app.security.jwt import decode_token

router = APIRouter(prefix="/auth", tags=["auth"])


def _unauthorized(message: str) -> ApiError:
    return ApiError("unauthorized", message, status_code=status.HTTP_401_UNAUTHORIZED)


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
    user = load_user(db, token_payload.sub)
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
