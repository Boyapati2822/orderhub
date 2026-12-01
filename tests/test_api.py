import pytest
from fastapi.testclient import TestClient

from services.orders.main import app, get_product_repository, orders


class FakeProductRepository:
    def __init__(self):
        self.rows = {}
        self.next_id = 1

    def get_by_name(self, name):
        return next((row for row in self.rows.values() if row.name == name), None)

    def get_product(self, product_id):
        return self.rows.get(product_id)

    def create_product(self, product):
        product.id = self.next_id
        self.rows[self.next_id] = product
        self.next_id += 1
        return product

    def list_products(self):
        return list(self.rows.values())

    def update_product(self, product_id, name, unit_price):
        row = self.rows.get(product_id)
        if row is None:
            return None
        row.name = name
        row.unit_price = unit_price
        return row

    def delete_product(self, product_id):
        return self.rows.pop(product_id, None) is not None

    def list_products_page(self, page, size, name=None):
        rows = sorted(self.rows.values(), key=lambda r: r.id)
        if name is not None:
            rows = [r for r in rows if name in r.name]
        start = (page - 1) * size
        return rows[start : start + size]


@pytest.fixture(autouse=True)
def fake_repo():
    repo = FakeProductRepository()
    app.dependency_overrides[get_product_repository] = lambda: repo
    yield repo
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def clear_orders():
    orders.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def create_product(client, name="Widget", unit_price=9.5):
    response = client.post("/products", json={"name": name, "unit_price": unit_price})
    return response.json()["id"]


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_product_returns_201(client):
    response = client.post("/products", json={"name": "Widget", "unit_price": 9.5})
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Widget"
    assert body["unit_price"] == 9.5
    assert "id" in body


def test_create_duplicate_product_name_returns_409(client):
    client.post("/products", json={"name": "Widget", "unit_price": 9.5})
    response = client.post("/products", json={"name": "Widget", "unit_price": 1.0})
    assert response.status_code == 409


@pytest.mark.parametrize("payload", [{"name": "Widget"}, {"unit_price": 9.5}, {}])
def test_invalid_product_body_returns_422(client, payload):
    response = client.post("/products", json=payload)
    assert response.status_code == 422


def test_list_products_returns_all(client):
    create_product(client, "Widget")
    create_product(client, "Gadget", 12.0)
    response = client.get("/products")
    assert response.status_code == 200
    names = sorted(p["name"] for p in response.json())
    assert names == ["Gadget", "Widget"]


def test_get_existing_product_returns_200(client):
    product_id = create_product(client)
    response = client.get(f"/products/{product_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Widget"


def test_get_missing_product_returns_404(client):
    response = client.get("/products/999")
    assert response.status_code == 404


def test_update_product_returns_200(client):
    product_id = create_product(client)
    response = client.put(
        f"/products/{product_id}", json={"name": "Gadget", "unit_price": 12.0}
    )
    assert response.status_code == 200
    assert response.json() == {"id": product_id, "name": "Gadget", "unit_price": 12.0}


def test_update_missing_product_returns_404(client):
    response = client.put("/products/999", json={"name": "Gadget", "unit_price": 12.0})
    assert response.status_code == 404


def test_delete_product_returns_204_then_404(client):
    product_id = create_product(client)
    assert client.delete(f"/products/{product_id}").status_code == 204
    assert client.get(f"/products/{product_id}").status_code == 404


def test_delete_missing_product_returns_404(client):
    response = client.delete("/products/999")
    assert response.status_code == 404


def test_create_order_returns_201(client):
    product_id = create_product(client)
    response = client.post(
        "/orders", json={"items": [{"product_id": product_id, "quantity": 2}]}
    )
    assert response.status_code == 201
    assert response.json()["items"][0]["quantity"] == 2


def test_create_order_with_unknown_product_returns_404(client):
    response = client.post(
        "/orders", json={"items": [{"product_id": 999, "quantity": 1}]}
    )
    assert response.status_code == 404


def test_get_order_returns_200_then_404_for_missing(client):
    product_id = create_product(client)
    order_id = client.post(
        "/orders", json={"items": [{"product_id": product_id, "quantity": 2}]}
    ).json()["id"]
    assert client.get(f"/orders/{order_id}").status_code == 200
    assert client.get("/orders/does-not-exist").status_code == 404


def test_list_products_pagination_returns_one_page(client):
    for name in ["A", "B", "C"]:
        create_product(client, name)
    response = client.get("/products", params={"page": 2, "size": 2})
    assert response.status_code == 200
    assert [p["name"] for p in response.json()] == ["C"]


def test_404_uses_problem_details(client):
    response = client.get("/products/999")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["status"] == 404
    assert response.json()["title"] == "Not Found"
