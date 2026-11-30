import jwt as pyjwt
from fastapi import APIRouter, Request, status
from sqlalchemy.orm import Session

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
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


def _audit(
    db: Session,
    request: Request,
    *,
    actor_type: str,
    action: str,
    actor_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    after: dict | None = None,
) -> None:
    AuditService(db).record(
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        after=after,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbDep, request: Request) -> TokenResponse:
    user = authenticate(db, payload.username, payload.password)
    if user is None:
        _audit(
            db,
            request,
            actor_type="anonymous",
            action="auth.login_failed",
            after={"username": payload.username},
        )
        raise _unauthorized("用户名或密码错误")

    _audit(
        db,
        request,
        actor_type="user",
        action="auth.login",
        actor_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
        after={"username": user.username},
    )
    return issue_tokens(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: DbDep, request: Request) -> TokenResponse:
    try:
        token_payload = decode_token(payload.refresh_token, "refresh")
    except pyjwt.InvalidTokenError as exc:
        raise _unauthorized("无效或过期的刷新令牌") from exc

    user = load_user(db, token_payload.sub)
    _audit(
        db,
        request,
        actor_type="user",
        action="auth.refresh",
        actor_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
    )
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
