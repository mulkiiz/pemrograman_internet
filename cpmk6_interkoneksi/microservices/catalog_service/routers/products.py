"""Endpoint produk pada Catalog Service dengan resolusi identitas lintas-service."""

from fastapi import APIRouter, Depends, HTTPException, status
import httpx
from sqlmodel import Session

import crud
from config import (
    HTTP_TIMEOUT_SECONDS,
    IDENTITY_SERVICE_URL,
    INTERNAL_API_KEY,
    ORDER_SERVICE_URL,
)
from database import get_session
from models import Product
from schemas import ProductCreate, ProductRead, ProductUpdate
from security import TokenUser, get_current_token_user, require_roles

router = APIRouter(tags=["Products"])


async def _resolve_supplier_id(user: TokenUser) -> int:
    """Ambil supplier_id dari klaim JWT, atau fallback ke Identity Service bila belum ada di token."""
    if user.supplier_id is not None:
        return user.supplier_id

    url = f"{IDENTITY_SERVICE_URL}/internal/suppliers/by-user/{user.user_id}"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, headers={"X-Internal-Key": INTERNAL_API_KEY})
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timeout saat memeriksa profil supplier di Identity Service",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity Service tidak dapat dihubungi",
        ) from exc

    if resp.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akun supplier ini belum memiliki profil supplier",
        )
    if resp.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Identity Service mengembalikan status {resp.status_code}",
        )
    return int(resp.json()["id"])


@router.get("/products", response_model=list[ProductRead])
@router.get("/products/", response_model=list[ProductRead], include_in_schema=False)
def list_products(
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(get_current_token_user),
) -> list[Product]:
    active_only = current_user.role == "buyer"
    return crud.get_products(session, active_only=active_only)


@router.get("/products/{product_id}", response_model=ProductRead)
def read_product(
    product_id: int,
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(get_current_token_user),
) -> Product:
    product = crud.get_product(session, product_id)
    if product is None or (current_user.role == "buyer" and not product.is_active):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    return product


@router.get("/supplier/products", response_model=list[ProductRead])
async def list_my_products(
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(require_roles("supplier")),
) -> list[Product]:
    supplier_id = await _resolve_supplier_id(current_user)
    return crud.get_products_by_supplier(session, supplier_id)


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
@router.post("/products/", response_model=ProductRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_product(
    data: ProductCreate,
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(require_roles("supplier")),
) -> Product:
    supplier_id = await _resolve_supplier_id(current_user)
    if crud.get_product_by_sku(session, data.sku) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="SKU produk sudah terdaftar",
        )
    return crud.create_product(session, supplier_id, data)


@router.put("/products/{product_id}", response_model=ProductRead)
async def update_product(
    product_id: int,
    data: ProductUpdate,
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(require_roles("supplier")),
) -> Product:
    supplier_id = await _resolve_supplier_id(current_user)
    product = crud.get_product(session, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    if product.supplier_id != supplier_id:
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
async def delete_product(
    product_id: int,
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(require_roles("supplier")),
) -> dict[str, bool]:
    supplier_id = await _resolve_supplier_id(current_user)
    product = crud.get_product(session, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    if product.supplier_id != supplier_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak berhak menghapus produk milik supplier lain",
        )

    # Validasi riwayat order melalui HTTP internal ke Order Service.
    url = f"{ORDER_SERVICE_URL}/internal/products/{product_id}/has-orders"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, headers={"X-Internal-Key": INTERNAL_API_KEY})
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timeout saat memeriksa riwayat order di Order Service",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Order Service tidak dapat dihubungi untuk validasi riwayat produk",
        ) from exc

    if resp.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Order Service mengembalikan status {resp.status_code}",
        )

    if resp.json().get("has_orders", False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Produk sudah tercatat pada riwayat order dan tidak boleh dihapus permanen. "
                "Gunakan PUT /products/{id} dengan is_active=false untuk menonaktifkan."
            ),
        )

    crud.delete_product(session, product)
    return {"ok": True}
