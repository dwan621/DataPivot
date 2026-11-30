from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=256)
    display_name: str = Field(min_length=1, max_length=128)
    email: str | None = None
    roles: list[str] = Field(default_factory=list)


class UserRead(BaseModel):
    id: str
    username: str
    display_name: str
    email: str | None = None
    is_active: bool
    roles: list[str]


class UserList(BaseModel):
    items: list[UserRead]
    total: int


class RoleRead(BaseModel):
    id: str
    code: str
    name: str
    description: str | None = None


class RoleList(BaseModel):
    items: list[RoleRead]
