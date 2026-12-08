"""Run the sensor viewer: python -m visualize (with src/ on PYTHONPATH)."""

import argparse
import logging

from aiohttp import web

from visualize.server import create_app
from visualize.source import ObservationSource


def main():
    parser = argparse.ArgumentParser(description="Web viewer for CoRobot sensor data (read-only).")
    parser.add_argument("--robot-host", default="172.16.27.90")
    parser.add_argument("--robot-port", type=int, default=8891)
    parser.add_argument("--host", default="127.0.0.1", help="web server bind address")
    parser.add_argument("--port", type=int, default=8080, help="web server port")
    parser.add_argument("--state-hz", type=float, default=10.0, help="state polling rate")
    parser.add_argument("--image-hz", type=float, default=5.0, help="camera refresh rate, 0 disables")
    args = parser.parse_args()
    if args.state_hz <= 0:
        parser.error("--state-hz must be > 0")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    def client_factory():
        from corobot_client_cpp.remote_env_client import RemoteEnvClient

        client = RemoteEnvClient(host=args.robot_host, port=args.robot_port, rpc_timeout=5.0)
        client.setup()
        return client

    source = ObservationSource(client_factory, state_hz=args.state_hz, image_hz=args.image_hz,
                               robot=f"{args.robot_host}:{args.robot_port}")
    app = create_app(source)

    async def on_startup(_app):
        source.start()

    async def on_cleanup(_app):
        source.stop()

    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    web.run_app(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
