"""Model ORM khusus Catalog Service (hanya tabel Product)."""

from sqlmodel import Field, SQLModel


class Product(SQLModel, table=True):
    __tablename__ = "product"

    id: int | None = Field(default=None, primary_key=True)
    # Pada arsitektur microservis, supplier_id adalah referensi ID antar-service (bukan SQL FK).
    supplier_id: int = Field(index=True)
    sku: str = Field(index=True, unique=True)
    name: str
    category: str
    price: float
    stock: int
    is_active: bool = Field(default=True)
