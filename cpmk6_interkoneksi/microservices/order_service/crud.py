"""Operasi database Order Service."""

from sqlmodel import Session, select

from models import ItemOrder, Order


def save_order(
    session: Session,
    buyer_id: int,
    total_amount: float,
    reserved_items: list[dict],
) -> Order:
    try:
        order = Order(buyer_id=buyer_id, total_amount=total_amount)
        session.add(order)
        session.flush()

        for item in reserved_items:
            session.add(
                ItemOrder(
                    order_id=order.id,  # type: ignore[arg-type]
                    product_id=item["product_id"],
                    product_name=item["name"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                    subtotal=item["subtotal"],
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


def product_has_orders(session: Session, product_id: int) -> bool:
    stmt = select(ItemOrder.id).where(ItemOrder.product_id == product_id)
    return session.exec(stmt).first() is not None
