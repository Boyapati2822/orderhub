from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.orders.db import ProductRow


class ProductRepository:
    def __init__(self, session: Session):
        self.session = session

    def create_product(self, product: ProductRow) -> ProductRow:
        self.session.add(product)
        self.session.commit()
        return product

    def get_product(self, product_id: int) -> ProductRow | None:
        return self.session.get(ProductRow, product_id)

    def get_by_name(self, name: str) -> ProductRow | None:
        return self.session.scalar(select(ProductRow).where(ProductRow.name == name))

    def list_products(self) -> list[ProductRow]:
        return list(self.session.scalars(select(ProductRow)).all())

    def update_product(
        self, product_id: int, name: str, unit_price: Decimal
    ) -> ProductRow | None:
        row = self.session.get(ProductRow, product_id)
        if row is None:
            return None
        row.name = name
        row.unit_price = unit_price
        self.session.commit()
        return row

    def delete_product(self, product_id: int) -> bool:
        row = self.session.get(ProductRow, product_id)
        if row is None:
            return False
        self.session.delete(row)
        self.session.commit()
        return True

    def list_products_page(
        self, page: int, size: int, name: str | None = None
    ) -> list[ProductRow]:
        query = select(ProductRow)
        if name is not None:
            query = query.where(ProductRow.name.contains(name))
        query = query.order_by(ProductRow.id).limit(size).offset((page - 1) * size)
        return list(self.session.scalars(query).all())
