"""Endpoint pembelian (order) untuk Buyer dan pemantauan untuk Admin."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

import crud
from database import get_session
from models import Order, User
from schemas import OrderCreate, OrderRead
from security import require_roles

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=OrderRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_order(
    data: OrderCreate,
    session: Session = Depends(get_session),
    buyer: User = Depends(require_roles("buyer")),
) -> Order:
    if buyer.id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identitas buyer tidak valid",
        )
    return crud.create_order_atomic(session, buyer.id, data.items)


@router.get("", response_model=list[OrderRead])
@router.get("/", response_model=list[OrderRead], include_in_schema=False)
def list_orders(
    session: Session = Depends(get_session),
    current_user: User = Depends(require_roles("admin", "buyer")),
) -> list[Order]:
    if current_user.role == "admin":
        return crud.get_orders(session)
    return crud.get_orders_by_buyer(session, current_user.id)  # type: ignore[arg-type]


@router.get("/{order_id}", response_model=OrderRead)
def read_order(
    order_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_roles("admin", "buyer")),
) -> Order:
    order = crud.get_order(session, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order tidak ditemukan",
        )
    if current_user.role == "buyer" and order.buyer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak berhak melihat order milik buyer lain",
        )
    return order
