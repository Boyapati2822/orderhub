import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from services.orders.repository import ProductRepository


def test_create_and_search_product(engine):
    db = Session(engine)
    repo = ProductRepository(db)
    row = repo.create("phone", 15)
    assert row.id == 1
    result = repo.list_all(page=1, size=10, name="PHO")
    assert [p.name for p in result] == ["phone"]
    db.close()


def test_get_product(engine):
    db = Session(engine)
    repo = ProductRepository(db)
    row = repo.create("phone", 15)
    assert repo.get(row.id).name == "phone"
    db.close()


def test_duplicate_name_rejected(engine):
    db = Session(engine)
    repo = ProductRepository(db)
    repo.create("phone", 15)
    with pytest.raises(IntegrityError):
        repo.create("phone", 20)
    db.close()


def test_pagination(engine):
    db = Session(engine)
    repo = ProductRepository(db)
    repo.create("phone", 15)
    repo.create("laptop", 200)
    repo.create("mouse", 25)
    page2 = repo.list_all(page=2, size=2)
    assert [p.name for p in page2] == ["mouse"]
    db.close()


def test_update_and_delete(engine):
    db = Session(engine)
    repo = ProductRepository(db)
    row = repo.create("phone", 15)
    repo.update(row, "phone", 20)
    assert repo.get(row.id).unit_price == 20
    repo.delete(row)
    assert repo.get(row.id) is None
    db.close()
