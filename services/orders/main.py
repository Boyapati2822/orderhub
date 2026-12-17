from http import HTTPStatus

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from services.orders import cache
from services.orders.db import get_db
from services.orders.models import Order, Product
from services.orders.repository import OrderRepository, ProductRepository

app = FastAPI()


def get_product_repo(db: Session = Depends(get_db)) -> ProductRepository:
    return ProductRepository(db)


def get_order_repo(db: Session = Depends(get_db)) -> OrderRepository:
    return OrderRepository(db)


@app.exception_handler(HTTPException)
def problem_details(request: Request, exc: HTTPException):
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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/products", status_code=201)
def create_product(
    product: Product, repo: ProductRepository = Depends(get_product_repo)
):
    if repo.get_by_name(product.name):
        raise HTTPException(status_code=409, detail="Product name already exists")
    return repo.create(product.name, product.unit_price)


@app.get("/products")
def get_products(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    name: str | None = None,
    repo: ProductRepository = Depends(get_product_repo),
):
    return repo.list_all(page, size, name)


@app.get("/products/{id}")
def get_product(id: int, repo: ProductRepository = Depends(get_product_repo)):
    cached = cache.get_product(id)
    if cached is not None:
        return Product.model_validate_json(cached)
    row = repo.get(id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    cache.set_product(
        id, Product.model_validate(row, from_attributes=True).model_dump_json()
    )
    return row


@app.put("/products/{id}")
def update_product(
    id: int, product: Product, repo: ProductRepository = Depends(get_product_repo)
):
    row = repo.get(id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    updated = repo.update(row, product.name, product.unit_price)
    cache.delete_product(id)
    return updated


@app.delete("/products/{id}", status_code=204)
def delete_product(id: int, repo: ProductRepository = Depends(get_product_repo)):
    row = repo.get(id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    repo.delete(row)
    cache.delete_product(id)


@app.post("/orders", status_code=201)
def create_order(
    order: Order,
    products: ProductRepository = Depends(get_product_repo),
    orders: OrderRepository = Depends(get_order_repo),
):
    for item in order.items:
        if products.get(item.product_id) is None:
            raise HTTPException(
                status_code=404, detail=f"Product {item.product_id} not found"
            )
    return orders.create(order.items)


@app.get("/orders")
def get_orders(orders: OrderRepository = Depends(get_order_repo)):
    return orders.list_all()


@app.get("/orders/{id}")
def get_order(id: int, orders: OrderRepository = Depends(get_order_repo)):
    order = orders.get(id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
