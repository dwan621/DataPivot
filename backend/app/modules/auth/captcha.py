import hmac
import secrets
import string
from datetime import UTC, datetime, timedelta

import jwt as pyjwt

from app.config import get_settings
from app.errors import ApiError


def create_captcha() -> tuple[str, str, str]:
    code = "".join(
        secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4)
    )
    now = datetime.now(UTC)
    captcha_id = pyjwt.encode(
        {
            "type": "captcha",
            "code": code,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        get_settings().secret_key,
        algorithm="HS256",
    )
    image = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" '
        'role="img" aria-label="图形验证码">'
        '<rect width="100%" height="100%" fill="#f3f4f6"/>'
        f'<text x="60" y="29" text-anchor="middle" font-size="24" '
        f'font-family="monospace" fill="#0f6b5c" letter-spacing="4">{code}</text>'
        "</svg>"
    )
    return captcha_id, image, code


def verify_captcha(captcha_id: str, code: str) -> None:
    try:
        payload = pyjwt.decode(
            captcha_id, get_settings().secret_key, algorithms=["HS256"]
        )
    except pyjwt.InvalidTokenError as exc:
        raise ApiError("captcha_invalid", "验证码已过期，请刷新", status_code=400) from exc
    if payload.get("type") != "captcha" or not hmac.compare_digest(
        str(payload.get("code", "")), code.strip().upper()
    ):
        raise ApiError("captcha_invalid", "验证码错误", status_code=400)
