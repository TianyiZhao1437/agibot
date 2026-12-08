import numpy as np

from read_images import save_images
from read_obs import summarize


def test_summarize_nested(sample_obs):
    lines = summarize(sample_obs)
    assert "protocol_version: '1.1.6'" in lines
    assert any(line.startswith("states: dict(") for line in lines)
    assert any(line.strip().startswith("hand_joint_states: None") for line in lines)


def test_summarize_truncates_long_values():
    lines = summarize({"x": "a" * 500}, width=20)
    assert lines == ["x: '" + "a" * 19 + "..."]


def test_save_images(sample_obs, tmp_path):
    paths = save_images(sample_obs, tmp_path)
    names = sorted(p.name for p in paths)
    assert names == ["head.jpg", "head_depth.npy"]
    assert (tmp_path / "head.jpg").read_bytes() == sample_obs["images"]["head"]["image_data"]
    depth = np.load(tmp_path / "head_depth.npy")
    assert depth.shape == (2, 2)
    assert depth.tolist() == [[0, 1000], [2000, 3000]]
