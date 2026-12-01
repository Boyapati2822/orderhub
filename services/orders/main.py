import uuid
from decimal import Decimal
from http import HTTPStatus

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from services.orders.db import ProductRow, get_session
from services.orders.repository import ProductRepository


class Product(BaseModel):
    name: str
    unit_price: float


class OrderItem(BaseModel):
    product_id: int
    quantity: int


class Order(BaseModel):
    items: list[OrderItem]


app = FastAPI()


@app.exception_handler(HTTPException)
async def problem_details(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "type": "about:blank",
            "title": HTTPStatus(exc.status_code).phrase,
            "status": exc.status_code,
            "detail": exc.detail,
        },
        media_type="application/problem+json",
    )


orders: dict[str, Order] = {}


def get_order_store() -> dict[str, Order]:
    return orders


def get_product_repository(
    session: Session = Depends(get_session),
) -> ProductRepository:
    return ProductRepository(session)


def product_out(p: ProductRow) -> dict:
    return {"id": p.id, "name": p.name, "unit_price": float(p.unit_price)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/products", status_code=status.HTTP_201_CREATED)
def create_product(
    product: Product,
    repo: ProductRepository = Depends(get_product_repository),
):
    if repo.get_by_name(product.name) is not None:
        raise HTTPException(status_code=409, detail="Product name already exists")
    row = ProductRow(name=product.name, unit_price=Decimal(str(product.unit_price)))
    return product_out(repo.create_product(row))


@app.get("/products/{product_id}", status_code=status.HTTP_200_OK)
def get_product(
    product_id: int,
    repo: ProductRepository = Depends(get_product_repository),
):
    p = repo.get_product(product_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product_out(p)


@app.put("/products/{product_id}", status_code=status.HTTP_200_OK)
def update_product(
    product_id: int,
    product: Product,
    repo: ProductRepository = Depends(get_product_repository),
):
    p = repo.update_product(product_id, product.name, Decimal(str(product.unit_price)))
    if p is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product_out(p)


@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    repo: ProductRepository = Depends(get_product_repository),
):
    if not repo.delete_product(product_id):
        raise HTTPException(status_code=404, detail="Product not found")


@app.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(
    order: Order,
    repo: ProductRepository = Depends(get_product_repository),
    order_store: dict[str, Order] = Depends(get_order_store),
):
    for item in order.items:
        if repo.get_product(item.product_id) is None:
            raise HTTPException(
                status_code=404,
                detail=f"Product {item.product_id} not found",
            )
    order_id = str(uuid.uuid4())
    order_store[order_id] = order
    return {"id": order_id, **order.model_dump()}


@app.get("/orders/{order_id}", status_code=status.HTTP_200_OK)
def get_order(
    order_id: str,
    store: dict[str, Order] = Depends(get_order_store),
):
    if order_id not in store:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"id": order_id, **store[order_id].model_dump()}


@app.get("/products", status_code=status.HTTP_200_OK)
def list_products(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    name: str | None = None,
    repo: ProductRepository = Depends(get_product_repository),
):
    return [product_out(p) for p in repo.list_products_page(page, size, name)]
