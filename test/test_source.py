import json
import time

import pytest

from visualize.source import ObservationSource


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return FakeClock()


def make_source(client, clock, **kw):
    return ObservationSource(lambda: client, clock=clock, robot="fake:1", **kw)


def test_poll_once_caches_states_and_images(fake_client, clock):
    src = make_source(fake_client, clock)
    src.poll_once()

    snap = src.snapshot()
    assert snap["seq"] == 1
    assert snap["protocol_version"] == "1.1.6"
    assert snap["states"]["head_joint_states"] == [0.0, 0.1, 0.2]
    assert snap["states"]["nan_field"] == [None, 1.0]
    json.dumps(snap, allow_nan=False)

    assert [c["name"] for c in snap["cameras"]] == ["head", "head_depth"]
    assert "image_data" not in snap["cameras"][0]
    assert snap["cameras_unavailable"] == ["hand_left"]
    assert src.image("head")[0] == "image/jpeg"
    assert src.image("head_depth")[0] == "image/png"
    assert src.image("hand_left") is None


def test_images_follow_image_rate(fake_client, clock):
    src = make_source(fake_client, clock, state_hz=10, image_hz=2)
    for _ in range(6):  # 6 polls, 0.125 s apart -> images at t=0 and t=0.5
        src.poll_once()
        clock.t += 0.125
    assert [c["include_images"] for c in fake_client.calls] == [True, False, False, False, True, False]
    # image cache survives state-only polls
    assert src.image("head") is not None
    assert src.snapshot()["cameras"]


def test_image_rate_zero_disables_images(fake_client, clock):
    src = make_source(fake_client, clock, image_hz=0)
    src.poll_once()
    assert fake_client.calls[0]["include_images"] is False
    assert src.snapshot()["cameras"] == []


def test_status_reports_rate(fake_client, clock):
    src = make_source(fake_client, clock)
    assert src.status()["connected"] is False
    for _ in range(5):
        src.poll_once()
        clock.t += 0.1
    status = src.status()
    assert status["connected"] is True
    assert status["samples"] == 5
    assert status["state_hz_measured"] == pytest.approx(10.0, rel=0.01)


def test_background_thread_reconnects_after_error(fake_client):
    created = []

    def factory():
        created.append(1)
        return fake_client

    fake_client.fail_next = 1
    src = ObservationSource(factory, state_hz=50, image_hz=0)
    src.start()
    try:
        deadline = time.time() + 5
        while src.seq < 3 and time.time() < deadline:
            time.sleep(0.02)
    finally:
        src.stop()
    assert src.seq >= 3
    assert len(created) == 2  # first client dropped after the error
    assert fake_client.closed
    assert src.status()["connected"] is True


def test_error_marks_disconnected(fake_client, clock):
    src = make_source(fake_client, clock)
    fake_client.fail_next = 1
    with pytest.raises(ConnectionError):
        src.poll_once()
    src._drop_client(ConnectionError("simulated"))
    status = src.status()
    assert status["connected"] is False
    assert "simulated" in status["last_error"]


def test_only_read_only_client_methods_used(fake_client, clock):
    # FakeClient raises AssertionError on any other attribute (e.g. execute_action).
    src = make_source(fake_client, clock)
    for _ in range(3):
        src.poll_once()
        clock.t += 1
    src.stop()
    assert fake_client.closed


def test_fault_code_sent_as_string(fake_client, clock):
    fake_client.obs["states"]["faults"][0]["fault_code"] = 72905317502943238
    src = make_source(fake_client, clock)
    src.poll_once()
    assert src.snapshot()["states"]["faults"][0]["fault_code"] == "72905317502943238"
