from confluent_kafka import Consumer

consumer = Consumer(
    {
        "bootstrap.servers": "127.0.0.1:9092",
        "group.id": "billing_group",
        "auto.offset.reset": "earliest",
    }
)


def assigned(consumer, partitions):
    print("I got partitions:", [p.partition for p in partitions])


consumer.subscribe(["orders-test"], on_assign=assigned)

while True:
    msg = consumer.poll(timeout=1.0)
    if msg is None:
        continue
    print(msg.key(), msg.value(), "partition", msg.partition(), "offset", msg.offset())
