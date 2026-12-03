import uuid
from typing import Literal

from pydantic import BaseModel, Field


class DepartmentBrief(BaseModel):
    id: str
    name: str
    code: str


class CaptchaResponse(BaseModel):
    captcha_id: str
    image: str
    debug_code: str | None = None


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    captcha_id: str | None = None
    captcha_code: str | None = None
    department_id: uuid.UUID | None = None


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=256)
    display_name: str = Field(min_length=1, max_length=128)
    email: str | None = None
    department_id: uuid.UUID | None = None


class SwitchDepartmentRequest(BaseModel):
    department_id: uuid.UUID


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    active_department_id: str | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


class MeResponse(BaseModel):
    id: str
    username: str
    display_name: str
    roles: list[str]
    permissions: list[str]
    departments: list[DepartmentBrief] = Field(default_factory=list)
    active_department_id: str | None = None
