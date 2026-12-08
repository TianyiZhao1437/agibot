import json
import struct
import zlib

import numpy as np
import pytest

from visualize.encode import depth_to_png, encode_png_gray, image_for_http, sanitize


def _png_dims(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", png[16:24])
    return width, height


def _png_pixels(png):
    width, height = _png_dims(png)
    idat_len = struct.unpack(">I", png[33:37])[0]
    raw = zlib.decompress(png[41:41 + idat_len])
    rows = np.frombuffer(raw, np.uint8).reshape(height, width + 1)
    assert (rows[:, 0] == 0).all()  # filter type 0
    return rows[:, 1:]


def test_sanitize_makes_json_safe():
    data = {"a": [float("nan"), float("inf"), 1.5], "b": b"bytes", "c": np.float32(2.0),
            "d": np.arange(3), 1: (1, 2)}
    out = sanitize(data)
    assert out == {"a": [None, None, 1.5], "b": None, "c": 2.0, "d": [0, 1, 2], "1": [1, 2]}
    json.dumps(out, allow_nan=False)


def test_encode_png_gray_roundtrip():
    img = np.array([[0, 128], [255, 7], [1, 2]], np.uint8)
    png = encode_png_gray(img)
    assert _png_dims(png) == (2, 3)
    assert (_png_pixels(png) == img).all()


def test_depth_to_png_near_is_bright_and_invalid_is_black():
    depth = np.array([[0, 1000], [2000, 3000]], np.uint16)
    pixels = _png_pixels(depth_to_png(depth.tobytes(), 2, 2))
    assert pixels[0, 0] == 0
    assert pixels[0, 1] == 255
    assert pixels[0, 1] > pixels[1, 0] > pixels[1, 1] > 0


def test_depth_to_png_all_invalid():
    pixels = _png_pixels(depth_to_png(bytes(8), 2, 2))
    assert (pixels == 0).all()


def test_image_for_http_jpeg_passthrough(sample_obs):
    img = sample_obs["images"]["head"]
    assert image_for_http(img) == ("image/jpeg", img["image_data"])


def test_image_for_http_depth(sample_obs):
    content_type, body = image_for_http(sample_obs["images"]["head_depth"])
    assert content_type == "image/png"
    assert _png_dims(body) == (2, 2)


def test_image_for_http_bad_size_raises():
    with pytest.raises(ValueError):
        image_for_http({"encoding": "RAW16", "width": 4, "height": 4, "image_data": bytes(8)})
