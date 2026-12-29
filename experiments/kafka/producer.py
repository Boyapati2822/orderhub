from confluent_kafka import Producer

producer = Producer({"bootstrap.servers": "127.0.0.1:9092"})


def delivered(err, msg):
    print(msg.key(), "-> partition", msg.partition(), "offset", msg.offset())


for round_number in range(2):
    for key in ["order-1", "order-2", "order-3"]:
        producer.produce(
            "orders-test", key=key, value=f"event {round_number}", callback=delivered
        )

producer.flush()
