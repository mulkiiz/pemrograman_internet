"""Operasi CRUD dan transaksi atomik untuk Monolitik ElektroMart."""

from collections import defaultdict

from fastapi import HTTPException, status
from sqlmodel import Session, select

from models import ItemOrder, Order, Product, Supplier, User
from schemas import (
    OrderItemInput,
    ProductCreate,
    ProductUpdate,
    SupplierCreate,
    SupplierUpdate,
)


# --- User ---

def get_user(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)


def get_user_by_username(session: Session, username: str) -> User | None:
    return session.exec(select(User).where(User.username == username)).first()


def get_users(session: Session) -> list[User]:
    return list(session.exec(select(User).order_by(User.id)).all())


def create_user(
    session: Session, username: str, password_hash: str, role: str
) -> User:
    user = User(username=username, password_hash=password_hash, role=role)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


# --- Supplier ---

def get_suppliers(session: Session) -> list[Supplier]:
    return list(session.exec(select(Supplier).order_by(Supplier.id)).all())


def get_supplier(session: Session, supplier_id: int) -> Supplier | None:
    return session.get(Supplier, supplier_id)


def get_supplier_by_user_id(session: Session, user_id: int) -> Supplier | None:
    return session.exec(select(Supplier).where(Supplier.user_id == user_id)).first()


def create_supplier(session: Session, data: SupplierCreate) -> Supplier:
    supplier = Supplier(**data.model_dump())
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


def update_supplier(
    session: Session, supplier: Supplier, data: SupplierUpdate
) -> Supplier:
    for key, value in data.model_dump().items():
        setattr(supplier, key, value)
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


def supplier_has_products(session: Session, supplier_id: int) -> bool:
    stmt = select(Product.id).where(Product.supplier_id == supplier_id)
    return session.exec(stmt).first() is not None


def delete_supplier(session: Session, supplier: Supplier) -> None:
    session.delete(supplier)
    session.commit()


# --- Product ---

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


def product_has_orders(session: Session, product_id: int) -> bool:
    stmt = select(ItemOrder.id).where(ItemOrder.product_id == product_id)
    return session.exec(stmt).first() is not None


def delete_product(session: Session, product: Product) -> None:
    session.delete(product)
    session.commit()


# --- Order (Transaksi Atomik Database Tunggal) ---

def create_order_atomic(
    session: Session, buyer_id: int, items: list[OrderItemInput]
) -> Order:
    """Memeriksa stok, menyimpan Order + ItemOrder, dan mengurangi stok dalam satu transaksi."""
    # Gabungkan jumlah bila product_id yang sama dikirim lebih dari sekali.
    requested_qty: dict[int, int] = defaultdict(int)
    for item in items:
        requested_qty[item.product_id] += item.quantity

    total_amount = 0.0
    prepared_lines: list[tuple[Product, int, float, float]] = []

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
        prepared_lines.append((product, qty, unit_price, subtotal))

    try:
        order = Order(buyer_id=buyer_id, total_amount=total_amount)
        session.add(order)
        session.flush()  # Dapatkan order.id sebelum menyimpan ItemOrder.

        for product, qty, unit_price, subtotal in prepared_lines:
            product.stock -= qty
            session.add(product)
            session.add(
                ItemOrder(
                    order_id=order.id,  # type: ignore[arg-type]
                    product_id=product.id,  # type: ignore[arg-type]
                    quantity=qty,
                    unit_price=unit_price,
                    subtotal=subtotal,
                )
            )
        session.commit()
    except Exception:
        session.rollback()
        raise

    session.refresh(order)
    return order


def get_orders(session: Session) -> list[Order]:
    return list(session.exec(select(Order).order_by(Order.id)).all())


def get_orders_by_buyer(session: Session, buyer_id: int) -> list[Order]:
    stmt = select(Order).where(Order.buyer_id == buyer_id).order_by(Order.id)
    return list(session.exec(stmt).all())


def get_order(session: Session, order_id: int) -> Order | None:
    return session.get(Order, order_id)
