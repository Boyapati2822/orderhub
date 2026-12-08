import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from services.orders.models import OrderItem
from services.orders.repository import OrderRepository, ProductRepository


def test_create_and_get_order(engine):
    db = Session(engine)
    phone = ProductRepository(db).create("phone", 15)
    orders = OrderRepository(db)
    order = orders.create([OrderItem(product_id=phone.id, quantity=2)])
    saved = orders.get(order.id)
    assert saved.items == [OrderItem(product_id=phone.id, quantity=2)]
    db.close()


def test_order_with_unknown_product_rejected(engine):
    db = Session(engine)
    with pytest.raises(IntegrityError):
        OrderRepository(db).create([OrderItem(product_id=99, quantity=1)])
    db.close()
