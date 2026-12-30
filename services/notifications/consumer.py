import json
import os
import time

from confluent_kafka import Consumer, Producer
from sqlalchemy.exc import IntegrityError, OperationalError

from services.notifications.tables import NotificationRow
from services.orders.db import SessionLocal

consumer = Consumer(
    {
        "bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:9092"),
        "group.id": "notifications",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    }
)
consumer.subscribe(["order-events"])

producer = Producer(
    {"bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:9092")}
)


def build_email(event_type, payload):
    if event_type == "order.created":
        return f"Your order {payload['order_id']} has been created!"
    elif event_type == "order.status_changed":
        return f"Your order {payload['order_id']} is now {payload['new_status']}!"
    else:
        return None


def save_notification(event_id, event_type, order_id, email_body):
    with SessionLocal() as db:
        db.add(
            NotificationRow(
                event_id=event_id,
                event_type=event_type,
                order_id=order_id,
                email_body=email_body,
            )
        )
        db.commit()


def send_to_dlq(msg, reason):
    producer.produce(
        "order-events.dlq", key=msg.key(), value=msg.value(), headers={"error": reason}
    )
    producer.flush()


def save_with_retry(event_id, event_type, order_id, email_body):
    for attempt in range(3):
        try:
            save_notification(event_id, event_type, order_id, email_body)
            return True
        except OperationalError:
            print("save failed, attempt", attempt + 1)
            time.sleep(2)
    return False


while True:
    msg = consumer.poll(timeout=1.0)
    if msg is None:
        continue
    if msg.error():
        print("error:", msg.error())
        continue
    if msg.headers() is None:
        send_to_dlq(msg, "poison: no headers")
        consumer.commit(message=msg, asynchronous=False)
        continue
    headers = dict(msg.headers())
    event_id = headers["event_id"].decode()
    event_type = headers["event_type"].decode()
    payload = json.loads(msg.value())
    email_body = build_email(event_type, payload)
    if email_body is None:
        send_to_dlq(msg, "poison: no email body")
        consumer.commit(message=msg, asynchronous=False)
        print("poison: unknown event type", event_type)
        continue
    try:
        saved = save_with_retry(event_id, event_type, payload["order_id"], email_body)
        if not saved:
            send_to_dlq(msg, "db down after 3 retries")
            consumer.commit(message=msg, asynchronous=False)
            continue
        print("email:", email_body)
    except IntegrityError:
        print("duplicate: duplicate event id", event_id)

    consumer.commit(message=msg, asynchronous=False)
