"""Schema request dan response untuk Order Service."""

from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime


class OrderItemInput(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class OrderCreate(BaseModel):
    items: list[OrderItemInput] = Field(min_length=1)


class ItemOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    subtotal: float


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    buyer_id: int
    total_amount: float
    created_at: NaiveDatetime
    items: list[ItemOrderRead] = []
