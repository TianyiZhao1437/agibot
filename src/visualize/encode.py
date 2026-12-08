"""Convert CoRobot observation data into browser-friendly forms."""

import math
import struct
import zlib

import numpy as np


def sanitize(value):
    """Return a JSON-safe copy: drop bytes, map NaN/inf to None, unwrap numpy."""
    if isinstance(value, dict):
        return {str(k): sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v) for v in value]
    if isinstance(value, (bytes, bytearray, memoryview)):
        return None
    if isinstance(value, np.ndarray):
        return sanitize(value.tolist())
    if isinstance(value, np.generic):
        return sanitize(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def encode_png_gray(img):
    """Encode a 2D uint8 array as a grayscale PNG."""
    img = np.ascontiguousarray(img, dtype=np.uint8)
    height, width = img.shape
    rows = np.concatenate([np.zeros((height, 1), np.uint8), img], axis=1)  # filter byte 0 per row

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows.tobytes(), 6)) + chunk(b"IEND", b""))


def depth_to_png(data, width, height):
    """Render uint16 depth as grayscale PNG. Near is bright, 0 (invalid) is black."""
    depth = np.frombuffer(data, dtype=np.uint16).reshape(height, width)
    out = np.zeros((height, width), np.uint8)
    valid = depth > 0
    if valid.any():
        lo = float(depth[valid].min())
        span = max(float(depth[valid].max()) - lo, 1.0)
        out[valid] = (255 - (depth[valid] - lo) * 254 / span).astype(np.uint8)
    return encode_png_gray(out)


def image_for_http(img):
    """Return (content_type, body) for one observation image packet."""
    encoding = str(img.get("encoding", "")).upper()
    data = bytes(img["image_data"])
    if encoding == "JPEG":
        return "image/jpeg", data
    if encoding == "PNG":
        return "image/png", data
    return "image/png", depth_to_png(data, int(img["width"]), int(img["height"]))
