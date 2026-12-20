from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.db import get_db
from app.models import Patient, User
from app.schemas.auth import RegisterRequest, Token, UserRead
from app.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]


def invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Incorrect email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post("/register", response_model=UserRead, status_code=201)
def register(data: RegisterRequest, db: DbSession) -> User:
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise HTTPException(status_code=409, detail="Email already registered")
    patient = Patient(
        given_name=data.given_name,
        family_name=data.family_name,
        birth_date=data.birth_date,
        gender=data.gender,
    )
    db.add(patient)
    db.flush()
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        role="patient",
        patient_id=patient.id,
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


@router.post("/token", response_model=Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession
) -> Token:
    email = form.username.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(form.password, DUMMY_HASH)
        raise invalid_credentials()
    if not verify_password(form.password, user.password_hash) or not user.is_active:
        raise invalid_credentials()
    return Token(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserRead)
def read_me(current_user: CurrentUser) -> User:
    return current_user
