import os

import redis

redis_client = redis.Redis.from_url(
    os.environ.get("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True
)


def get_product(id: int):
    return redis_client.get(f"product:{id}")


def set_product(id, value):
    redis_client.set(f"product:{id}", value, ex=300)


def delete_product(id: int):
    redis_client.delete(f"product:{id}")


def get_idempotency(key: str):
    return redis_client.get(f"idempotency:{key}")


def set_idempotency(key: str, value: str):
    redis_client.set(f"idempotency:{key}", value, ex=86400)
