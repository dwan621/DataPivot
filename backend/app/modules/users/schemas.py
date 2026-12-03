from pydantic import BaseModel, Field


class UserDepartmentRead(BaseModel):
    id: str
    name: str
    code: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=256)
    display_name: str = Field(min_length=1, max_length=128)
    email: str | None = None
    roles: list[str] = Field(default_factory=list)
    department_ids: list[str] = Field(default_factory=list)


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    email: str | None = None
    is_active: bool | None = None
    roles: list[str] | None = None
    department_ids: list[str] | None = None


class PasswordReset(BaseModel):
    password: str = Field(min_length=6, max_length=256)


class UserRead(BaseModel):
    id: str
    username: str
    display_name: str
    email: str | None = None
    is_active: bool
    roles: list[str]
    departments: list[UserDepartmentRead] = Field(default_factory=list)


class UserList(BaseModel):
    items: list[UserRead]
    total: int


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    permissions: list[str] | None = None


class RoleRead(BaseModel):
    id: str
    code: str
    name: str
    description: str | None = None
    permissions: list[str] = Field(default_factory=list)


class RoleList(BaseModel):
    items: list[RoleRead]


class PermissionRead(BaseModel):
    id: str
    code: str
    name: str
    type: str


class PermissionList(BaseModel):
    items: list[PermissionRead]
