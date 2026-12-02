"""Model ORM untuk Identity Service (User dan Supplier)."""

from typing import Optional

from sqlmodel import Field, Relationship, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    role: str = Field(default="buyer")
    is_active: bool = Field(default=True)

    supplier: Optional["Supplier"] = Relationship(back_populates="user")


class Supplier(SQLModel, table=True):
    __tablename__ = "supplier"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True, index=True)
    name: str
    contact: str

    user: User | None = Relationship(back_populates="supplier")
