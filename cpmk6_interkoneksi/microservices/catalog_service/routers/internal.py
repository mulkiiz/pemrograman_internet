"""Endpoint internal Catalog Service (reservasi & kompensasi stok antar-service)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

import crud
from database import get_session
from models import Product
from schemas import ProductRead, ReserveStockRequest, ReserveStockResponse
from security import verify_internal_key

router = APIRouter(
    prefix="/internal",
    tags=["Internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/suppliers/{supplier_id}/has-products")
def check_supplier_has_products(
    supplier_id: int, session: Session = Depends(get_session)
) -> dict[str, bool]:
    return {"has_products": crud.supplier_has_products(session, supplier_id)}


@router.get("/products/{product_id}", response_model=ProductRead)
def internal_get_product(
    product_id: int, session: Session = Depends(get_session)
) -> Product:
    product = crud.get_product(session, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Produk tidak ditemukan",
        )
    return product


@router.post("/products/reserve", response_model=ReserveStockResponse)
def internal_reserve_stock(
    data: ReserveStockRequest, session: Session = Depends(get_session)
) -> ReserveStockResponse:
    return crud.reserve_stock_atomic(session, data.items)


@router.post("/products/release")
def internal_release_stock(
    data: ReserveStockRequest, session: Session = Depends(get_session)
) -> dict[str, bool]:
    crud.release_stock_atomic(session, data.items)
    return {"released": True}
