"""Read-only checks against the real CoRobot service.

Skipped unless ROBOT_HOST is set, e.g.:
    ROBOT_HOST=172.16.27.90 pytest test/test_robot_live.py
"""

import os

import pytest

HOST = os.environ.get("ROBOT_HOST")
PORT = int(os.environ.get("ROBOT_PORT", "8891"))

pytestmark = pytest.mark.skipif(not HOST, reason="ROBOT_HOST not set")


@pytest.fixture
def env():
    from corobot_client_cpp.remote_env_client import RemoteEnvClient

    client = RemoteEnvClient(host=HOST, port=PORT, rpc_timeout=15.0)
    client.setup()
    yield client
    client.close()


def test_states(env):
    obs = env.get_observation(include_images=False, include_states=True)
    assert obs["protocol_version"]
    states = obs["states"]
    assert len(states["arm_joint_states"]) == 14
    assert len(states["head_joint_states"]) == 3
    assert obs["timestamps"]["states"] > 0


def test_images(env):
    obs = env.get_observation(include_images=True, include_states=False)
    images = {k: v for k, v in obs["images"].items() if v is not None}
    assert images, "no camera returned an image"
    for img in images.values():
        assert img["image_data"]
        assert img["width"] > 0 and img["height"] > 0
