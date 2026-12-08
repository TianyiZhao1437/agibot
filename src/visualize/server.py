"""HTTP + WebSocket server for the sensor viewer."""

import asyncio
import json
from pathlib import Path

from aiohttp import WSMsgType, web

STATIC_DIR = Path(__file__).parent / "static"
SOURCE_KEY = web.AppKey("source", object)
PUSH_CHECK_S = 0.05


def _dumps(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


async def index(request):
    return web.FileResponse(STATIC_DIR / "index.html")


async def status(request):
    return web.json_response(request.app[SOURCE_KEY].status(), dumps=_dumps)


async def snapshot(request):
    snap = request.app[SOURCE_KEY].snapshot()
    if snap is None:
        return web.json_response({"error": "no data yet"}, status=503)
    return web.json_response(snap, dumps=_dumps)


async def camera(request):
    item = request.app[SOURCE_KEY].image(request.match_info["name"])
    if item is None:
        raise web.HTTPNotFound(text="camera not available")
    content_type, body = item
    return web.Response(body=body, content_type=content_type,
                        headers={"Cache-Control": "no-store"})


async def websocket(request):
    """Push {status, data} whenever a new observation arrives."""
    source = request.app[SOURCE_KEY]
    ws = web.WebSocketResponse(heartbeat=20)
    await ws.prepare(request)

    async def pusher():
        last_seq = None
        while not ws.closed:
            seq = source.seq
            if seq != last_seq:
                last_seq = seq
                await ws.send_str(_dumps({"status": source.status(), "data": source.snapshot()}))
            await asyncio.sleep(PUSH_CHECK_S)

    task = asyncio.create_task(pusher())
    try:
        async for msg in ws:  # drain client frames so close is handled
            if msg.type == WSMsgType.ERROR:
                break
    finally:
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, ConnectionResetError):
            pass
    return ws


def create_app(source):
    app = web.Application()
    app[SOURCE_KEY] = source
    app.router.add_get("/", index)
    app.router.add_get("/api/status", status)
    app.router.add_get("/api/snapshot", snapshot)
    app.router.add_get("/api/camera/{name}", camera)
    app.router.add_get("/ws", websocket)
    app.router.add_static("/static", STATIC_DIR)
    return app
