import uuid

import jwt as pyjwt
from fastapi import APIRouter, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import AuditService
from app.config import get_settings
from app.deps import get_client_ip, get_trace_id
from app.errors import ApiError
from app.models import Role, User
from app.modules.auth.captcha import create_captcha, verify_captcha
from app.modules.auth.schemas import (
    CaptchaResponse,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    SwitchDepartmentRequest,
    TokenResponse,
)
from app.modules.auth.service import (
    authenticate,
    department_briefs,
    issue_tokens,
    resolve_department,
    roles_and_permissions,
)
from app.modules.org.models import Department
from app.security.current_user import CurrentUser, DbDep, load_user
from app.security.jwt import decode_token
from app.security.passwords import hash_password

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


@router.get("/captcha", response_model=CaptchaResponse)
def captcha() -> CaptchaResponse:
    captcha_id, image, code = create_captcha()
    settings = get_settings()
    return CaptchaResponse(
        captcha_id=captcha_id,
        image=image,
        debug_code=code if settings.app_env == "test" else None,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbDep, request: Request) -> TokenResponse:
    settings = get_settings()
    if settings.captcha_enabled:
        if not payload.captcha_id or not payload.captcha_code:
            raise ApiError("captcha_required", "请输入验证码", status_code=400)
        verify_captcha(payload.captcha_id, payload.captcha_code)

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

    if payload.department_id is not None:
        department = resolve_department(user, payload.department_id)
    elif settings.require_department_selection and len(user.departments) > 1:
        raise ApiError(
            "department_required",
            "请选择登录部门",
            status_code=409,
            details={
                "departments": [item.model_dump() for item in department_briefs(user)]
            },
        )
    else:
        department = user.departments[0] if user.departments else None

    _audit(
        db,
        request,
        actor_type="user",
        action="auth.login",
        actor_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
        after={
            "username": user.username,
            "department_id": str(department.id) if department else None,
        },
    )
    return issue_tokens(user, str(department.id) if department else None)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: DbDep, request: Request) -> TokenResponse:
    try:
        token_payload = decode_token(payload.refresh_token, "refresh")
    except pyjwt.InvalidTokenError as exc:
        raise _unauthorized("无效或过期的刷新令牌") from exc

    user = load_user(db, token_payload.sub)
    department = None
    if token_payload.department_id:
        try:
            department = resolve_department(
                user, uuid.UUID(token_payload.department_id)
            )
        except (ValueError, ApiError):
            department = user.departments[0] if user.departments else None
    _audit(
        db,
        request,
        actor_type="user",
        action="auth.refresh",
        actor_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
    )
    return issue_tokens(user, str(department.id) if department else None)


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser, request: Request) -> MeResponse:
    roles, permissions = roles_and_permissions(user)
    token_payload = getattr(request.state, "token_payload", None)
    active = token_payload.department_id if token_payload else None
    department_ids = {str(department.id) for department in user.departments}
    if active not in department_ids:
        active = str(user.departments[0].id) if user.departments else None
    return MeResponse(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        roles=roles,
        permissions=permissions,
        departments=department_briefs(user),
        active_department_id=active,
    )


@router.post("/switch-department", response_model=TokenResponse)
def switch_department(
    payload: SwitchDepartmentRequest,
    user: CurrentUser,
    db: DbDep,
    request: Request,
) -> TokenResponse:
    department = resolve_department(user, payload.department_id)
    _audit(
        db,
        request,
        actor_type="user",
        action="auth.switch_department",
        actor_id=str(user.id),
        resource_type="department",
        resource_id=str(payload.department_id),
    )
    return issue_tokens(user, str(department.id) if department else None)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest, db: DbDep, request: Request
) -> TokenResponse:
    settings = get_settings()
    if not settings.registration_enabled:
        raise ApiError(
            "registration_disabled", "注册功能未开放，请联系管理员", status_code=403
        )
    if db.scalar(select(User).where(User.username == payload.username)):
        raise ApiError("conflict", "用户名已存在", status_code=409)

    department = None
    if payload.department_id is not None:
        department = db.get(Department, payload.department_id)
        if department is None:
            raise ApiError("invalid_department", "部门不存在", status_code=400)

    viewer = db.scalar(select(Role).where(Role.code == "viewer"))
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        email=payload.email,
        is_active=True,
        roles=[viewer] if viewer is not None else [],
        departments=[department] if department is not None else [],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _audit(
        db,
        request,
        actor_type="user",
        action="auth.register",
        actor_id=str(user.id),
        resource_type="user",
        resource_id=str(user.id),
        after={"username": user.username},
    )
    return issue_tokens(user, str(department.id) if department else None)
