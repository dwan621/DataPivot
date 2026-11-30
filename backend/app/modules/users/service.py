from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Role, User
from app.modules.users.schemas import UserCreate
from app.security.passwords import hash_password


def list_users(db: Session, limit: int, offset: int) -> tuple[list[User], int]:
    total = int(db.scalar(select(func.count()).select_from(User)) or 0)
    users = list(
        db.scalars(select(User).order_by(User.username).offset(offset).limit(limit))
    )
    return users, total


def create_user(db: Session, payload: UserCreate) -> User:
    roles = (
        list(db.scalars(select(Role).where(Role.code.in_(payload.roles))))
        if payload.roles
        else []
    )
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        email=payload.email,
        roles=roles,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def list_roles(db: Session) -> list[Role]:
    return list(db.scalars(select(Role).order_by(Role.code)))
