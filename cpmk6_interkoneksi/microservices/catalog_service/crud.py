"""Operasi database dan reservasi stok atomik pada Catalog Service."""

from collections import defaultdict

from fastapi import HTTPException, status
from sqlmodel import Session, select

from models import Product
from schemas import (
    ProductCreate,
    ProductUpdate,
    ReservedItemSnapshot,
    ReserveStockResponse,
    StockItemRequest,
)


def get_products(session: Session, active_only: bool = False) -> list[Product]:
    stmt = select(Product)
    if active_only:
        stmt = stmt.where(Product.is_active == True)  # noqa: E712
    return list(session.exec(stmt.order_by(Product.id)).all())


def get_products_by_supplier(session: Session, supplier_id: int) -> list[Product]:
    stmt = (
        select(Product)
        .where(Product.supplier_id == supplier_id)
        .order_by(Product.id)
    )
    return list(session.exec(stmt).all())


def get_product(session: Session, product_id: int) -> Product | None:
    return session.get(Product, product_id)


def get_product_by_sku(session: Session, sku: str) -> Product | None:
    return session.exec(select(Product).where(Product.sku == sku)).first()


def supplier_has_products(session: Session, supplier_id: int) -> bool:
    stmt = select(Product.id).where(Product.supplier_id == supplier_id)
    return session.exec(stmt).first() is not None


def create_product(
    session: Session, supplier_id: int, data: ProductCreate
) -> Product:
    product = Product(supplier_id=supplier_id, **data.model_dump())
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


def update_product(
    session: Session, product: Product, data: ProductUpdate
) -> Product:
    for key, value in data.model_dump().items():
        setattr(product, key, value)
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


def delete_product(session: Session, product: Product) -> None:
    session.delete(product)
    session.commit()


def reserve_stock_atomic(
    session: Session, items: list[StockItemRequest]
) -> ReserveStockResponse:
    """Memvalidasi seluruh item dan mengurangi stok secara atomik di catalog.db."""
    requested_qty: dict[int, int] = defaultdict(int)
    for item in items:
        requested_qty[item.product_id] += item.quantity

    snapshots: list[ReservedItemSnapshot] = []
    products_to_update: list[tuple[Product, int]] = []
    total_amount = 0.0

    for product_id, qty in requested_qty.items():
        product = session.get(Product, product_id)
        if product is None or not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Produk dengan id={product_id} tidak ditemukan atau nonaktif",
            )
        if product.stock < qty:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Stok produk '{product.name}' (id={product_id}) tidak cukup: "
                    f"tersedia {product.stock}, diminta {qty}"
                ),
            )
        unit_price = float(product.price)
        subtotal = unit_price * qty
        total_amount += subtotal
        products_to_update.append((product, qty))
        snapshots.append(
            ReservedItemSnapshot(
                product_id=product_id,
                sku=product.sku,
                name=product.name,
                unit_price=unit_price,
                quantity=qty,
                subtotal=subtotal,
            )
        )

    try:
        for product, qty in products_to_update:
            product.stock -= qty
            session.add(product)
        session.commit()
    except Exception:
        session.rollback()
        raise

    return ReserveStockResponse(items=snapshots, total_amount=total_amount)


def release_stock_atomic(session: Session, items: list[StockItemRequest]) -> None:
    """Aksi kompensasi (Saga Rollback): mengembalikan stok yang sebelumnya direservasi."""
    requested_qty: dict[int, int] = defaultdict(int)
    for item in items:
        requested_qty[item.product_id] += item.quantity

    try:
        for product_id, qty in requested_qty.items():
            product = session.get(Product, product_id)
            if product is not None:
                product.stock += qty
                session.add(product)
        session.commit()
    except Exception:
        session.rollback()
        raise
