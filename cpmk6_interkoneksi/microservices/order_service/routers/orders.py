"""Endpoint Order pada Order Service dengan pola Saga (Reserve + Compensating Release)."""

from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlmodel import Session

import clients
import crud
from database import get_session
from models import Order
from schemas import OrderCreate, OrderRead
from security import TokenUser, require_roles

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=OrderRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_order(
    data: OrderCreate,
    session: Session = Depends(get_session),
    buyer: TokenUser = Depends(require_roles("buyer")),
    x_simulate_failure: Annotated[str | None, Header()] = None,
) -> Order:
    # Gabungkan duplikat product_id dalam satu order.
    merged: dict[int, int] = defaultdict(int)
    for item in data.items:
        merged[item.product_id] += item.quantity
    items_payload = [
        {"product_id": pid, "quantity": qty} for pid, qty in merged.items()
    ]

    # Langkah 1 Saga: Reservasi stok & ambil harga resmi di Catalog Service.
    reserved = await clients.reserve_stock(items_payload)

    # Langkah 2 Saga: Simpan order ke orders.db. Bila gagal, jalankan kompensasi release_stock!
    try:
        if x_simulate_failure is not None and x_simulate_failure.lower() == "true":
            raise RuntimeError("Simulasi kegagalan penyimpanan Order setelah reservasi stok")

        return crud.save_order(
            session=session,
            buyer_id=buyer.user_id,
            total_amount=float(reserved["total_amount"]),
            reserved_items=reserved["items"],
        )
    except Exception as exc:
        compensated = await clients.release_stock(items_payload)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Penyimpanan order gagal; aksi kompensasi Saga (release stock) "
                f"{'berhasil' if compensated else 'gagal'} dijalankan: {exc}"
            ),
        ) from exc


@router.get("", response_model=list[OrderRead])
@router.get("/", response_model=list[OrderRead], include_in_schema=False)
def list_orders(
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(require_roles("admin", "buyer")),
) -> list[Order]:
    if current_user.role == "admin":
        return crud.get_orders(session)
    return crud.get_orders_by_buyer(session, current_user.user_id)


@router.get("/{order_id}", response_model=OrderRead)
def read_order(
    order_id: int,
    session: Session = Depends(get_session),
    current_user: TokenUser = Depends(require_roles("admin", "buyer")),
) -> Order:
    order = crud.get_order(session, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order tidak ditemukan",
        )
    if current_user.role == "buyer" and order.buyer_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak berhak melihat order milik buyer lain",
        )
    return order
