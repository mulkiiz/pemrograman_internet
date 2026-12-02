"""Model tabel ORM relasional untuk Monolitik ElektroMart."""

from datetime import datetime
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, Relationship, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    role: str = Field(default="buyer")
    is_active: bool = Field(default=True)

    supplier: Optional["Supplier"] = Relationship(back_populates="user")
    orders: list["Order"] = Relationship(back_populates="buyer")


class Supplier(SQLModel, table=True):
    __tablename__ = "supplier"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    name: str
    contact: str

    user: User | None = Relationship(back_populates="supplier")
    products: list["Product"] = Relationship(back_populates="supplier")


class Product(SQLModel, table=True):
    __tablename__ = "product"

    id: int | None = Field(default=None, primary_key=True)
    supplier_id: int = Field(foreign_key="supplier.id", index=True)
    sku: str = Field(index=True, unique=True)
    name: str
    category: str
    price: float
    stock: int
    is_active: bool = Field(default=True)

    supplier: Supplier | None = Relationship(back_populates="products")
    order_items: list["ItemOrder"] = Relationship(back_populates="product")


class Order(SQLModel, table=True):
    __tablename__ = "order"

    id: int | None = Field(default=None, primary_key=True)
    buyer_id: int = Field(foreign_key="user.id", index=True)
    total_amount: float
    created_at: NaiveDatetime = Field(default_factory=datetime.now)

    buyer: User | None = Relationship(back_populates="orders")
    items: list["ItemOrder"] = Relationship(back_populates="order")


class ItemOrder(SQLModel, table=True):
    __tablename__ = "item_order"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="order.id", index=True)
    product_id: int = Field(foreign_key="product.id", index=True)
    quantity: int
    unit_price: float
    subtotal: float

    order: Order | None = Relationship(back_populates="items")
    product: Product | None = Relationship(back_populates="order_items")
