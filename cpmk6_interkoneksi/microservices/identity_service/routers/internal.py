"""Endpoint internal Identity Service untuk komunikasi antar-service."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

import crud
from database import get_session
from models import Supplier, User
from schemas import SupplierRead, UserPublic
from security import verify_internal_key

router = APIRouter(
    prefix="/internal",
    tags=["Internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/users/{user_id}", response_model=UserPublic)
def internal_get_user(
    user_id: int, session: Session = Depends(get_session)
) -> User:
    user = crud.get_user(session, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User tidak ditemukan",
        )
    return user


@router.get("/suppliers/by-user/{user_id}", response_model=SupplierRead)
def internal_get_supplier_by_user(
    user_id: int, session: Session = Depends(get_session)
) -> Supplier:
    supplier = crud.get_supplier_by_user_id(session, user_id)
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profil supplier tidak ditemukan",
        )
    return supplier
