"""Endpoint manajemen profil supplier (khusus Admin)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

import crud
from database import get_session
from models import Supplier, User
from schemas import SupplierCreate, SupplierRead, SupplierUpdate
from security import require_roles

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.post("", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=SupplierRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_supplier(
    data: SupplierCreate,
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> Supplier:
    user = crud.get_user(session, data.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User tidak ditemukan",
        )
    if user.role != "supplier":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Profil supplier hanya dapat dibuat untuk user dengan role supplier",
        )
    if crud.get_supplier_by_user_id(session, data.user_id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User tersebut sudah memiliki profil supplier",
        )
    return crud.create_supplier(session, data)


@router.get("", response_model=list[SupplierRead])
@router.get("/", response_model=list[SupplierRead], include_in_schema=False)
def list_suppliers(
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> list[Supplier]:
    return crud.get_suppliers(session)


@router.get("/{supplier_id}", response_model=SupplierRead)
def read_supplier(
    supplier_id: int,
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> Supplier:
    supplier = crud.get_supplier(session, supplier_id)
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier tidak ditemukan",
        )
    return supplier


@router.put("/{supplier_id}", response_model=SupplierRead)
def update_supplier(
    supplier_id: int,
    data: SupplierUpdate,
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> Supplier:
    supplier = crud.get_supplier(session, supplier_id)
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier tidak ditemukan",
        )
    return crud.update_supplier(session, supplier, data)


@router.delete("/{supplier_id}")
def delete_supplier(
    supplier_id: int,
    session: Session = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
) -> dict[str, bool]:
    supplier = crud.get_supplier(session, supplier_id)
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier tidak ditemukan",
        )
    if crud.supplier_has_products(session, supplier_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supplier tidak dapat dihapus karena masih memiliki produk",
        )
    crud.delete_supplier(session, supplier)
    return {"ok": True}
