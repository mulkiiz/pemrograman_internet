"""Model ORM khusus Order Service (Order dan ItemOrder)."""

from datetime import datetime

from pydantic import NaiveDatetime
from sqlmodel import Field, Relationship, SQLModel


class Order(SQLModel, table=True):
    __tablename__ = "order"

    id: int | None = Field(default=None, primary_key=True)
    # buyer_id merujuk user di Identity Service (bukan SQL FK lintas database).
    buyer_id: int = Field(index=True)
    total_amount: float
    created_at: NaiveDatetime = Field(default_factory=datetime.now)

    items: list["ItemOrder"] = Relationship(back_populates="order")


class ItemOrder(SQLModel, table=True):
    __tablename__ = "item_order"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    # product_id dan product_name adalah snapshot dari Catalog Service saat checkout.
    product_id: int = Field(index=True)
    product_name: str = Field(default="")
    quantity: int
    unit_price: float
    subtotal: float

    order: Order | None = Relationship(back_populates="items")
