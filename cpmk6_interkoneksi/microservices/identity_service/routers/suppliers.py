"""Endpoint manajemen supplier pada Identity Service dengan validasi lintas-service ke Catalog Service."""

from fastapi import APIRouter, Depends, HTTPException, status
import httpx
from sqlmodel import Session

import crud
from config import CATALOG_SERVICE_URL, HTTP_TIMEOUT_SECONDS, INTERNAL_API_KEY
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
async def delete_supplier(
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

    # Pada microservis, produk berada di Catalog Service (database terpisah),
    # sehingga validasi relasi harus dilakukan melalui panggilan HTTP internal.
    url = f"{CATALOG_SERVICE_URL}/internal/suppliers/{supplier_id}/has-products"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, headers={"X-Internal-Key": INTERNAL_API_KEY})
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timeout saat memeriksa produk supplier di Catalog Service",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Catalog Service tidak dapat dihubungi untuk validasi penghapusan supplier",
        ) from exc

    if resp.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Catalog Service mengembalikan status {resp.status_code}",
        )

    if resp.json().get("has_products", False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supplier tidak dapat dihapus karena masih memiliki produk di Catalog Service",
        )

    crud.delete_supplier(session, supplier)
    return {"ok": True}
