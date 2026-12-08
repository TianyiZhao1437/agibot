import copy

import pytest

# Minimal JPEG-like payload; the viewer passes JPEG bytes through unchanged.
FAKE_JPEG = b"\xff\xd8\xff\xe0fake-jpeg\xff\xd9"

SAMPLE_OBS = {
    "protocol_version": "1.1.6",
    "timestamps": {"states": 1_796_701_543_579_639_705, "head": 1_796_701_543_579_639_705},
    "images": {
        "head": {"timestamp_ns": 1_796_701_543_579_639_705, "encoding": "JPEG",
                 "color_format": "RGB", "width": 640, "height": 400, "image_data": FAKE_JPEG},
        "head_depth": {"timestamp_ns": 1, "encoding": "RAW16", "width": 2, "height": 2,
                       "image_data": bytes([0, 0, 0xE8, 0x03, 0xD0, 0x07, 0xB8, 0x0B])},
        "hand_left": None,
    },
    "camera_params": {"head": None},
    "states": {
        "head_joint_states": [0.0, 0.1, 0.2],
        "arm_joint_states": [0.1 * i for i in range(14)],
        "waist_joint_states": [0.0] * 5,
        "gripper_states": [0.0, 0.0],
        "robot_position": [1.0, -1.8, 0.04],
        "robot_orientation": [0.0, 0.0, 0.0, 1.0],
        "end_pose": {"base_link": {"left_arm": {"position": [0.1, 0.3, 0.6],
                                                "orientation": [0.0, 0.0, 0.0, 1.0]}}},
        "err_code": [48],
        "err_msg": ["WBC safety: example"],
        "faults": [{"fault_code": 1, "severity": 1, "component": "MC",
                    "description": "example", "fault_type": "X", "guide": ""}],
        "hand_joint_states": None,
        "nan_field": [float("nan"), 1.0],
    },
}


@pytest.fixture
def sample_obs():
    return copy.deepcopy(SAMPLE_OBS)


class FakeClient:
    """Stands in for RemoteEnvClient. Any method besides the read-only ones fails the test."""

    def __init__(self, obs):
        self.obs = obs
        self.calls = []
        self.fail_next = 0
        self.closed = False

    def get_observation(self, include_images=True, include_states=True, decode_image=False):
        self.calls.append({"include_images": include_images, "include_states": include_states})
        if self.fail_next:
            self.fail_next -= 1
            raise ConnectionError("simulated network error")
        obs = copy.deepcopy(self.obs)
        if not include_images:
            obs["images"] = {k: None for k in obs["images"]}
        return obs

    def close(self):
        self.closed = True

    def __getattr__(self, name):
        raise AssertionError(f"viewer must not call RemoteEnvClient.{name}")


@pytest.fixture
def fake_client(sample_obs):
    return FakeClient(sample_obs)
