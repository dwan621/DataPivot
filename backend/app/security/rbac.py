from collections.abc import Callable

from fastapi import status

from app.errors import ApiError
from app.models import User
from app.security.current_user import CurrentUser


def require_permission(code: str) -> Callable[[User], User]:
    def dependency(user: CurrentUser) -> User:
        permissions = {
            permission.code for role in user.roles for permission in role.permissions
        }
        if code not in permissions:
            raise ApiError(
                "forbidden",
                f"缺少权限: {code}",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return dependency
