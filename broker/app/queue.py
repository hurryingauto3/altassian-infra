"""Redis-list queue. Stands in for SQS locally (spec 001)."""
from __future__ import annotations

import json
from typing import Any

import redis


class Queue:
    """RPUSH/BLPOP envelope around a single redis list key."""

    def __init__(self, url: str, key: str, *, client: "redis.Redis | None" = None) -> None:
        self._client = client if client is not None else redis.Redis.from_url(url, decode_responses=True)
        self._key = key

    @property
    def key(self) -> str:
        return self._key

    @property
    def client(self) -> "redis.Redis":
        return self._client

    def enqueue(self, message: dict[str, Any]) -> None:
        self._client.rpush(self._key, json.dumps(message))

    def dequeue(self, timeout: int) -> dict[str, Any] | None:
        result = self._client.blpop([self._key], timeout=timeout)
        if result is None:
            return None
        _key, payload = result
        return json.loads(payload)

    def requeue(self, message: dict[str, Any]) -> None:
        # LPUSH to the head so a redelivery is processed before newer tasks.
        self._client.lpush(self._key, json.dumps(message))

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except redis.RedisError:
            return False

    def close(self) -> None:
        self._client.close()
