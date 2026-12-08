from sqlalchemy.orm import Session

from services.orders.models import Order, OrderItem
from services.orders.tables import OrderItemRow, OrderRow, ProductRow


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_all(self, page: int, size: int, name: str | None = None):
        query = self.db.query(ProductRow)
        if name:
            query = query.filter(ProductRow.name.ilike(f"%{name}%"))
        query = query.order_by(ProductRow.id)
        return query.offset((page - 1) * size).limit(size).all()

    def get(self, id: int):
        return self.db.get(ProductRow, id)

    def get_by_name(self, name: str):
        return self.db.query(ProductRow).filter(ProductRow.name == name).first()

    def create(self, name: str, unit_price):
        row = ProductRow(name=name, unit_price=unit_price)
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def update(self, row: ProductRow, name: str, unit_price):
        row.name = name
        row.unit_price = unit_price
        self.db.commit()
        self.db.refresh(row)
        return row

    def delete(self, row: ProductRow):
        self.db.delete(row)
        self.db.commit()


class OrderRepository:
    def __init__(self, db: Session):
        self.db = db

    def to_order(self, order_row: OrderRow) -> Order:
        item_rows = (
            self.db.query(OrderItemRow)
            .filter(OrderItemRow.order_id == order_row.id)
            .all()
        )
        items = [
            OrderItem(product_id=i.product_id, quantity=i.quantity) for i in item_rows
        ]
        return Order(id=order_row.id, items=items)

    def create(self, items: list[OrderItem]) -> Order:
        order_row = OrderRow()
        self.db.add(order_row)
        self.db.flush()
        for item in items:
            self.db.add(
                OrderItemRow(
                    order_id=order_row.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                )
            )
        self.db.commit()
        return self.to_order(order_row)

    def list_all(self) -> list[Order]:
        return [self.to_order(row) for row in self.db.query(OrderRow).all()]

    def get(self, id: int) -> Order | None:
        row = self.db.get(OrderRow, id)
        if row is None:
            return None
        return self.to_order(row)
