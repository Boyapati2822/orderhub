from pydantic import BaseModel, Field


class Product(BaseModel):
    id: int | None = None
    name: str
    unit_price: float = Field(gt=0)


class Customer(BaseModel):
    id: int | None = None
    name: str
    email: str


class OrderItem(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class Order(BaseModel):
    id: int | None = None
    items: list[OrderItem]


class OrderStatusUpdate(BaseModel):
    status: str
