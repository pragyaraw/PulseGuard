"""
Redis is used for two real things here, not just listed in an architecture
diagram:

1. Rolling counters — INCR-with-EXPIRE current-window transaction counters
   per merchant, so the dashboard can show "transactions this window" cheaply
   without a Postgres round trip on every poll.
2. Pub/sub — Celery background tasks (detection runs, simulations) publish
   events on a per-merchant channel; the FastAPI WebSocket endpoint
   subscribes and forwards to connected browsers. This is what makes the
   live dashboard update without a page refresh.
"""

from __future__ import annotations

import json

import redis

from app.config import get_settings

settings = get_settings()
_redis_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


def rolling_counter_key(merchant_id: str, window_start_iso: str) -> str:
    return f"pulseguard:counter:{merchant_id}:{window_start_iso}"


def increment_rolling_counter(merchant_id: str, window_start_iso: str, by: int = 1, ttl_seconds: int = 3600) -> int:
    r = get_redis()
    key = rolling_counter_key(merchant_id, window_start_iso)
    pipe = r.pipeline()
    pipe.incrby(key, by)
    pipe.expire(key, ttl_seconds)
    result, _ = pipe.execute()
    return int(result)


def get_rolling_counter(merchant_id: str, window_start_iso: str) -> int:
    r = get_redis()
    val = r.get(rolling_counter_key(merchant_id, window_start_iso))
    return int(val) if val else 0


def channel_name(merchant_id: str) -> str:
    return f"pulseguard:events:{merchant_id}"


def publish_event(merchant_id: str, event_type: str, payload: dict) -> None:
    r = get_redis()
    r.publish(channel_name(merchant_id), json.dumps({"type": event_type, "payload": payload}))
