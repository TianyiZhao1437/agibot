import asyncio
import json

from aiohttp.test_utils import TestClient, TestServer

from visualize.server import create_app
from visualize.source import ObservationSource


def run(coro):
    return asyncio.run(coro)


async def _with_client(source, fn):
    client = TestClient(TestServer(create_app(source)))
    await client.start_server()
    try:
        return await fn(client)
    finally:
        await client.close()


def _source(fake_client, poll=True):
    src = ObservationSource(lambda: fake_client, robot="fake:1")
    if poll:
        src.poll_once()
    return src


def test_index_and_static(fake_client):
    async def check(client):
        resp = await client.get("/")
        assert resp.status == 200
        assert "G2 Sensor Viewer" in await resp.text()
        for path in ("/static/app.js", "/static/style.css"):
            assert (await client.get(path)).status == 200

    run(_with_client(_source(fake_client), check))


def test_snapshot_and_status(fake_client):
    async def check(client):
        snap = await (await client.get("/api/snapshot")).json()
        assert snap["states"]["arm_joint_states"][1] == 0.1
        status = await (await client.get("/api/status")).json()
        assert status["connected"] is True
        assert status["robot"] == "fake:1"

    run(_with_client(_source(fake_client), check))


def test_snapshot_before_data_is_503(fake_client):
    async def check(client):
        assert (await client.get("/api/snapshot")).status == 503

    run(_with_client(_source(fake_client, poll=False), check))


def test_camera_endpoint(fake_client, sample_obs):
    async def check(client):
        resp = await client.get("/api/camera/head")
        assert resp.status == 200
        assert resp.content_type == "image/jpeg"
        assert resp.headers["Cache-Control"] == "no-store"
        assert await resp.read() == sample_obs["images"]["head"]["image_data"]

        depth = await client.get("/api/camera/head_depth")
        assert depth.content_type == "image/png"

        assert (await client.get("/api/camera/hand_left")).status == 404
        assert (await client.get("/api/camera/nope")).status == 404

    run(_with_client(_source(fake_client), check))


def test_websocket_pushes_new_samples(fake_client):
    src = _source(fake_client)

    async def check(client):
        ws = await client.ws_connect("/ws")
        first = json.loads((await ws.receive(timeout=2)).data)
        assert first["data"]["seq"] == 1
        assert first["status"]["connected"] is True

        src.poll_once()
        second = json.loads((await ws.receive(timeout=2)).data)
        assert second["data"]["seq"] == 2
        await ws.close()

    run(_with_client(src, check))
