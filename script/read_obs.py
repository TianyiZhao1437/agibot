"""Read one CoRobot observation (states only) and print a summary.

Read-only: calls get_observation() once, never sends actions.

Usage:
    python script/read_obs.py [--host 172.16.27.90] [--port 8891]
"""

import argparse

DEFAULT_HOST = "172.16.27.90"
DEFAULT_PORT = 8891


def summarize(value, depth=0, max_depth=3, width=100):
    """Return a list of indented lines describing a nested observation."""
    lines = []
    pad = "  " * depth
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)) and depth < max_depth:
                lines.append(f"{pad}{key}: {type(item).__name__}({len(item)})")
                lines.extend(summarize(item, depth + 1, max_depth, width))
            else:
                lines.append(f"{pad}{key}: {_short(item, width)}")
    else:
        lines.append(f"{pad}{_short(value, width)}")
    return lines


def _short(value, width):
    text = repr(value)
    return text if len(text) <= width else text[:width] + "..."


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    from corobot_client_cpp.remote_env_client import RemoteEnvClient

    env = RemoteEnvClient(host=args.host, port=args.port)
    env.setup()
    try:
        obs = env.get_observation(include_images=False, include_states=True)
        print("\n".join(summarize(obs)))
    finally:
        env.close()


if __name__ == "__main__":
    main()
