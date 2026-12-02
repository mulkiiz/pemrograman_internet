"""Endpoint manajemen user pada Identity Service (khusus Admin)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

import crud
from database import get_session
from models import User
from schemas import UserCreate, UserPublic
from security import hash_password, require_roles

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=UserPublic, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_user(
    data: UserCreate,
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> User:
    if crud.get_user_by_username(session, data.username) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username sudah digunakan",
        )
    return crud.create_user(
        session,
        username=data.username,
        password_hash=hash_password(data.password),
        role=data.role,
    )


@router.get("", response_model=list[UserPublic])
@router.get("/", response_model=list[UserPublic], include_in_schema=False)
def list_users(
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> list[User]:
    return crud.get_users(session)
