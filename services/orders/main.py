import hashlib
from http import HTTPStatus

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from services.orders import cache
from services.orders.db import get_db
from services.orders.models import Order, OrderStatusUpdate, Product
from services.orders.repository import OrderRepository, ProductRepository

app = FastAPI()
v1 = APIRouter(prefix="/v1")


def make_etag(body: str) -> str:
    return '"' + hashlib.sha256(body.encode()).hexdigest() + '"'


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


@v1.post("/products", status_code=201)
def create_product(
    product: Product, repo: ProductRepository = Depends(get_product_repo)
):
    if repo.get_by_name(product.name):
        raise HTTPException(status_code=409, detail="Product name already exists")
    return repo.create(product.name, product.unit_price)


@v1.get("/products")
def get_products(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    name: str | None = None,
    repo: ProductRepository = Depends(get_product_repo),
):
    return repo.list_all(page, size, name)


@v1.get("/products/{id}")
def get_product(
    id: int, request: Request, repo: ProductRepository = Depends(get_product_repo)
):
    body = cache.get_product(id)
    if body is None:
        row = repo.get(id)
        if row is None:
            raise HTTPException(status_code=404, detail="Product not found")
        body = Product.model_validate(row, from_attributes=True).model_dump_json()
        cache.set_product(id, body)
    etag = make_etag(body)
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    return Response(content=body, media_type="application/json", headers={"ETag": etag})


@v1.put("/products/{id}")
def update_product(
    id: int, product: Product, repo: ProductRepository = Depends(get_product_repo)
):
    row = repo.get(id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    updated = repo.update(row, product.name, product.unit_price)
    cache.delete_product(id)
    return updated


@v1.delete("/products/{id}", status_code=204)
def delete_product(id: int, repo: ProductRepository = Depends(get_product_repo)):
    row = repo.get(id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    repo.delete(row)
    cache.delete_product(id)


@v1.post("/orders", status_code=201)
def create_order(
    order: Order,
    idempotency_key: str | None = Header(None),
    products: ProductRepository = Depends(get_product_repo),
    orders: OrderRepository = Depends(get_order_repo),
):
    if idempotency_key:
        saved = cache.get_idempotency(idempotency_key)
        if saved is not None:
            return Response(
                content=saved, media_type="application/json", status_code=201
            )
    for item in order.items:
        if products.get(item.product_id) is None:
            raise HTTPException(
                status_code=404, detail=f"Product {item.product_id} not found"
            )
    created = orders.create(order.items)
    if idempotency_key:
        cache.set_idempotency(
            idempotency_key,
            Order.model_validate(created, from_attributes=True).model_dump_json(),
        )
    return created


@v1.get("/orders")
def get_orders(orders: OrderRepository = Depends(get_order_repo)):
    return orders.list_all()


@v1.get("/orders/{id}")
def get_order(id: int, orders: OrderRepository = Depends(get_order_repo)):
    order = orders.get(id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@v1.patch("/orders/{id}/status")
def update_order(
    id: int, body: OrderStatusUpdate, orders: OrderRepository = Depends(get_order_repo)
):
    order_status = orders.update_order_status(id, body.status)
    if order_status is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order_status


app.include_router(v1)
