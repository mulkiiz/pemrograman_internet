"""Endpoint internal Order Service untuk pengecekan riwayat produk."""

from fastapi import APIRouter, Depends
from sqlmodel import Session

import crud
from database import get_session
from security import verify_internal_key

router = APIRouter(
    prefix="/internal",
    tags=["Internal"],
    dependencies=[Depends(verify_internal_key)],
)


@router.get("/products/{product_id}/has-orders")
def check_product_has_orders(
    product_id: int, session: Session = Depends(get_session)
) -> dict[str, bool]:
    return {"has_orders": crud.product_has_orders(session, product_id)}
