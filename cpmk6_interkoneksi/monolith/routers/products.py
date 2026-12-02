"""Endpoint katalog produk dan pengelolaan produk milik supplier."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

import crud
from database import get_session
from models import Product, Supplier, User
from schemas import ProductCreate, ProductRead, ProductUpdate
from security import get_current_user, require_roles

router = APIRouter(tags=["Products"])


def _get_supplier_profile(session: Session, user: User) -> Supplier:
    if user.id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identitas pengguna tidak valid",
        )
    supplier = crud.get_supplier_by_user_id(session, user.id)
    if supplier is None or supplier.id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akun supplier ini belum memiliki profil supplier",
        )
    return supplier


@router.get("/products", response_model=list[ProductRead])
@router.get("/products/", response_model=list[ProductRead], include_in_schema=False)
def list_products(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[Product]:
    active_only = current_user.role == "buyer"
    return crud.get_products(session, active_only=active_only)


@router.get("/products/{product_id}", response_model=ProductRead)
def read_product(
    product_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Product:
    product = crud.get_product(session, product_id)
    if product is None or (current_user.role == "buyer" and not product.is_active):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    return product


@router.get("/supplier/products", response_model=list[ProductRead])
def list_my_products(
    session: Session = Depends(get_session),
    current_user: User = Depends(require_roles("supplier")),
) -> list[Product]:
    supplier = _get_supplier_profile(session, current_user)
    return crud.get_products_by_supplier(session, supplier.id)  # type: ignore[arg-type]


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
@router.post("/products/", response_model=ProductRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_product(
    data: ProductCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_roles("supplier")),
) -> Product:
    supplier = _get_supplier_profile(session, current_user)
    if crud.get_product_by_sku(session, data.sku) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SKU produk sudah terdaftar",
        )
    return crud.create_product(session, supplier.id, data)  # type: ignore[arg-type]


@router.put("/products/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    data: ProductUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_roles("supplier")),
) -> Product:
    supplier = _get_supplier_profile(session, current_user)
    product = crud.get_product(session, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    if product.supplier_id != supplier.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak berhak mengubah produk milik supplier lain",
        )
    existing_sku = crud.get_product_by_sku(session, data.sku)
    if existing_sku is not None and existing_sku.id != product.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SKU produk sudah digunakan produk lain",
        )
    return crud.update_product(session, product, data)


@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_roles("supplier")),
) -> dict[str, bool]:
    supplier = _get_supplier_profile(session, current_user)
    product = crud.get_product(session, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    if product.supplier_id != supplier.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak berhak menghapus produk milik supplier lain",
        )
    if crud.product_has_orders(session, product_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Produk sudah tercatat pada riwayat order dan tidak boleh dihapus permanen. "
                "Gunakan PUT /products/{id} dengan is_active=false untuk menonaktifkan."
            ),
        )
    crud.delete_product(session, product)
    return {"ok": True}
