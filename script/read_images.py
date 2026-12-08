"""Fetch one CoRobot observation with images and save each camera frame.

Read-only: calls get_observation() once, never sends actions.
JPEG/PNG frames are saved as-is; other encodings are treated as uint16 depth
and saved as .npy (same rule as corobot_client_cpp.decode_image).

Usage:
    python script/read_images.py [--host 172.16.27.90] [--port 8891] [--out frames]
"""

import argparse
from pathlib import Path

import numpy as np

DEFAULT_HOST = "172.16.27.90"
DEFAULT_PORT = 8891


def save_images(obs, out_dir):
    """Save all non-empty images in obs to out_dir. Return the written paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, img in (obs.get("images") or {}).items():
        if img is None:
            continue
        data = img["image_data"]
        encoding = str(img.get("encoding", "")).upper()
        if encoding == "JPEG":
            path = out_dir / f"{name}.jpg"
            path.write_bytes(data)
        elif encoding == "PNG":
            path = out_dir / f"{name}.png"
            path.write_bytes(data)
        else:
            depth = np.frombuffer(data, dtype=np.uint16).reshape(img["height"], img["width"])
            path = out_dir / f"{name}.npy"
            np.save(path, depth)
        written.append(path)
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--out", default="frames", help="output directory")
    args = parser.parse_args()

    from corobot_client_cpp.remote_env_client import RemoteEnvClient

    env = RemoteEnvClient(host=args.host, port=args.port, rpc_timeout=15.0)
    env.setup()
    try:
        obs = env.get_observation(include_images=True, include_states=False)
    finally:
        env.close()

    for name, img in (obs.get("images") or {}).items():
        if img is not None:
            print(f"{name}: {img.get('encoding')} {img.get('width')}x{img.get('height')} "
                  f"ts={img.get('timestamp_ns')}")
    for path in save_images(obs, args.out):
        print(f"saved {path}")


if __name__ == "__main__":
    main()
