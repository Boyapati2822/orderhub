import pytest
from fastapi.testclient import TestClient

from services.orders import cache
from services.orders.main import app, get_order_repo, get_product_repo
from services.orders.models import Order, Product


class FakeRedis:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value

    def delete(self, key):
        self.data.pop(key, None)


class FakeProductRepository:
    def __init__(self):
        self.products = [
            Product(id=1, name="phone", unit_price=15),
            Product(id=2, name="Laptop", unit_price=200),
        ]
        self.next_id = 3

    def list_all(self, page, size, name=None):
        items = [p for p in self.products if not name or name.lower() in p.name.lower()]
        start = (page - 1) * size
        return items[start : start + size]

    def get(self, id):
        for product in self.products:
            if product.id == id:
                return product
        return None

    def get_by_name(self, name):
        for product in self.products:
            if product.name == name:
                return product
        return None

    def create(self, name, unit_price):
        product = Product(id=self.next_id, name=name, unit_price=unit_price)
        self.next_id += 1
        self.products.append(product)
        return product

    def update(self, row, name, unit_price):
        row.name = name
        row.unit_price = unit_price
        return row

    def delete(self, row):
        self.products.remove(row)


class FakeOrderRepository:
    def __init__(self):
        self.orders = []
        self.next_id = 1

    def create(self, items):
        order = Order(id=self.next_id, items=items)
        self.next_id += 1
        self.orders.append(order)
        return order

    def list_all(self):
        return self.orders

    def get(self, id):
        for order in self.orders:
            if order.id == id:
                return order
        return None


@pytest.fixture(autouse=True)
def fake_repos(monkeypatch):
    monkeypatch.setattr(cache, "redis_client", FakeRedis())
    product_repo = FakeProductRepository()
    order_repo = FakeOrderRepository()
    app.dependency_overrides[get_product_repo] = lambda: product_repo
    app.dependency_overrides[get_order_repo] = lambda: order_repo
    yield
    app.dependency_overrides.clear()


client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_product():
    response = client.post("/v1/products", json={"name": "Mouse", "unit_price": 25})
    assert response.status_code == 201
    assert response.json() == {"id": 3, "name": "Mouse", "unit_price": 25}


def test_create_duplicate_product_returns_409():
    response = client.post("/v1/products", json={"name": "phone", "unit_price": 15})
    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Conflict"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Mouse"},
        {"unit_price": 25},
        {"name": "Mouse", "unit_price": 0},
    ],
)
def test_create_product_invalid_returns_422(body):
    response = client.post("/v1/products", json=body)
    assert response.status_code == 422


def test_list_products():
    response = client.get("/v1/products")
    assert response.status_code == 200
    names = [p["name"] for p in response.json()]
    assert names == ["phone", "Laptop"]


def test_list_products_page_size():
    response = client.get("/v1/products?page=2&size=1")
    assert [p["name"] for p in response.json()] == ["Laptop"]


def test_list_products_name_filter():
    response = client.get("/v1/products?name=PHO")
    assert [p["name"] for p in response.json()] == ["phone"]


def test_list_products_page_zero_returns_422():
    response = client.get("/v1/products?page=0")
    assert response.status_code == 422


def test_get_product():
    response = client.get("/v1/products/1")
    assert response.status_code == 200
    assert response.json()["name"] == "phone"


def test_get_missing_product_returns_404():
    response = client.get("/v1/products/99")
    assert response.status_code == 404
    assert response.json()["title"] == "Not Found"


def test_update_product():
    response = client.put("/v1/products/1", json={"name": "phone", "unit_price": 20})
    assert response.status_code == 200
    assert response.json()["unit_price"] == 20


def test_update_missing_product_returns_404():
    response = client.put("/v1/products/99", json={"name": "x", "unit_price": 1})
    assert response.status_code == 404


def test_delete_product():
    response = client.delete("/v1/products/1")
    assert response.status_code == 204
    assert client.get("/v1/products/1").status_code == 404


def test_delete_missing_product_returns_404():
    response = client.delete("/v1/products/99")
    assert response.status_code == 404


def test_create_order():
    body = {"items": [{"product_id": 1, "quantity": 2}]}
    response = client.post("/v1/orders", json=body)
    assert response.status_code == 201
    assert response.json() == {"id": 1, "items": [{"product_id": 1, "quantity": 2}]}


def test_create_order_unknown_product_returns_404():
    body = {"items": [{"product_id": 99, "quantity": 1}]}
    response = client.post("/v1/orders", json=body)
    assert response.status_code == 404
    assert response.json()["detail"] == "Product 99 not found"


def test_create_order_quantity_zero_returns_422():
    body = {"items": [{"product_id": 1, "quantity": 0}]}
    response = client.post("/v1/orders", json=body)
    assert response.status_code == 422


def test_get_order():
    client.post("/v1/orders", json={"items": [{"product_id": 1, "quantity": 2}]})
    response = client.get("/v1/orders/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_get_missing_order_returns_404():
    response = client.get("/v1/orders/99")
    assert response.status_code == 404


def test_list_orders():
    client.post("/v1/orders", json={"items": [{"product_id": 1, "quantity": 2}]})
    response = client.get("/v1/orders")
    assert len(response.json()) == 1


def test_get_product_stores_in_cache():
    client.get("/v1/products/1")
    assert "product:1" in cache.redis_client.data


def test_get_product_etag_returns_304():
    first = client.get("/v1/products/1")
    etag = first.headers["etag"]
    second = client.get("/v1/products/1", headers={"If-None-Match": etag})
    assert second.status_code == 304


def test_create_order_same_idempotency_key_creates_once():
    first = client.post(
        "/v1/orders",
        json={"items": [{"product_id": 1, "quantity": 2}]},
        headers={"Idempotency-Key": "abc-123"},
    )
    second = client.post(
        "/v1/orders",
        json={"items": [{"product_id": 1, "quantity": 2}]},
        headers={"Idempotency-Key": "abc-123"},
    )
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/orders").json()) == 1
