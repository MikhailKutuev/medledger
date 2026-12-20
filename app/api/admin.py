import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import AdminUser
from app.db import get_db
from app.models import User
from app.schemas.auth import AdminCreateUser, AdminUpdateUser, UserRead
from app.security import hash_password

router = APIRouter(prefix="/admin", tags=["admin"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/users", response_model=UserRead, status_code=201)
def create_user(data: AdminCreateUser, _admin: AdminUser, db: DbSession) -> User:
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Email already registered"
        ) from None
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserRead])
def list_users(
    _admin: AdminUser,
    db: DbSession,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[User]:
    query = select(User).order_by(User.created_at).offset(skip).limit(limit)
    return list(db.scalars(query))


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID, data: AdminUpdateUser, admin: AdminUser, db: DbSession
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id and not data.is_active:
        raise HTTPException(
            status_code=400, detail="Administrators cannot deactivate themselves"
        )
    user.is_active = data.is_active
    db.commit()
    db.refresh(user)
    return user
