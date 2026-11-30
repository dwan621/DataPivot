from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User
from app.modules.auth.schemas import TokenResponse
from app.security.jwt import create_access_token, create_refresh_token
from app.security.passwords import verify_password


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def roles_and_permissions(user: User) -> tuple[list[str], list[str]]:
    roles = sorted({role.code for role in user.roles})
    permissions = sorted(
        {permission.code for role in user.roles for permission in role.permissions}
    )
    return roles, permissions


def issue_tokens(user: User) -> TokenResponse:
    roles, permissions = roles_and_permissions(user)
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(user.id), roles, permissions),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.jwt_access_ttl_minutes * 60,
    )
