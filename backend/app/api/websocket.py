from __future__ import annotations

import redis.asyncio as aioredis
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.config import get_settings
from app.database.redis_client import channel_name

router = APIRouter(tags=["websocket"])
settings = get_settings()


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket, merchant_id: str = Query(default=None)):
    await websocket.accept()
    merchant = merchant_id or settings.default_merchant_id
    redis_conn = aioredis.from_url(settings.redis_url, decode_responses=True)
    pubsub = redis_conn.pubsub()
    await pubsub.subscribe(channel_name(merchant))
    try:
        async for message in pubsub.listen():
            if message.get("type") == "message":
                await websocket.send_text(message["data"])
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel_name(merchant))
        await redis_conn.close()
