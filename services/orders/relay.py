import os
import time

from confluent_kafka import Producer
from sqlalchemy import func

from services.orders.db import SessionLocal
from services.orders.tables import OutboxRow

failed = []
producer = Producer(
    {"bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:9092")}
)


def delivery_report(err, msg):
    print(msg.key(), "-> partition", msg.partition(), "offset", msg.offset())
    if err is not None:
        failed.append(err)


def publish_order_pending():
    failed.clear()
    db = SessionLocal()
    rows = (
        db.query(OutboxRow)
        .filter(OutboxRow.published_at.is_(None))
        .order_by(OutboxRow.id.asc())
        .all()
    )
    for row in rows:
        Header = {"event_id": row.event_id, "event_type": row.event_type}
        producer.produce(
            "order-events",
            key=str(row.order_id),
            value=row.payload,
            headers=Header,
            callback=delivery_report,
        )
    producer.flush()
    if failed:
        db.close()
        return
    for row in rows:
        row.published_at = func.now()
    db.commit()
    db.close()


while True:
    publish_order_pending()
    time.sleep(1)
