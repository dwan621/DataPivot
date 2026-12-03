import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt as pyjwt
from pydantic import BaseModel

from app.config import get_settings

TokenType = Literal["access", "refresh"]


class TokenPayload(BaseModel):
    sub: str
    type: TokenType
    roles: list[str] = []
    permissions: list[str] = []
    department_id: str | None = None
    iat: int
    exp: int
    jti: str


def _encode(claims: dict[str, object], ttl: timedelta) -> str:
    now = datetime.now(UTC)
    payload = {
        **claims,
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return pyjwt.encode(payload, get_settings().secret_key, algorithm="HS256")


def create_access_token(
    subject: str,
    roles: list[str],
    permissions: list[str],
    department_id: str | None = None,
    ttl_minutes: int | None = None,
) -> str:
    settings = get_settings()
    minutes = settings.jwt_access_ttl_minutes if ttl_minutes is None else ttl_minutes
    return _encode(
        {
            "sub": subject,
            "type": "access",
            "roles": roles,
            "permissions": permissions,
            "department_id": department_id,
        },
        timedelta(minutes=minutes),
    )


def create_refresh_token(
    subject: str,
    department_id: str | None = None,
    ttl_days: int | None = None,
) -> str:
    settings = get_settings()
    days = settings.jwt_refresh_ttl_days if ttl_days is None else ttl_days
    return _encode(
        {"sub": subject, "type": "refresh", "department_id": department_id},
        timedelta(days=days),
    )


def decode_token(token: str, expected_type: TokenType | None = None) -> TokenPayload:
    payload = pyjwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    token_type = payload.get("type")
    if token_type not in ("access", "refresh"):
        raise pyjwt.InvalidTokenError("invalid token type")
    if expected_type is not None and token_type != expected_type:
        raise pyjwt.InvalidTokenError("unexpected token type")
    return TokenPayload(**payload)
