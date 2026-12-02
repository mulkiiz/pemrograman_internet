"""Schema request dan response untuk Catalog Service."""

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60)
    price: float = Field(gt=0)
    stock: int = Field(ge=0)


class ProductUpdate(ProductCreate):
    is_active: bool = True


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    sku: str
    name: str
    category: str
    price: float
    stock: int
    is_active: bool


class StockItemRequest(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class ReserveStockRequest(BaseModel):
    items: list[StockItemRequest] = Field(min_length=1)


class ReservedItemSnapshot(BaseModel):
    product_id: int
    sku: str
    name: str
    unit_price: float
    quantity: int
    subtotal: float


class ReserveStockResponse(BaseModel):
    items: list[ReservedItemSnapshot]
    total_amount: float
