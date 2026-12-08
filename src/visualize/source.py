"""Background poller that keeps the latest CoRobot observation in memory.

Read-only by design: the only client methods used are setup(),
get_observation() and close(). One robot connection is shared by all browsers.
"""

import logging
import threading
import time

from visualize.encode import image_for_http, sanitize

log = logging.getLogger(__name__)

IMAGE_META_KEYS = ("encoding", "color_format", "width", "height", "timestamp_ns")


class ObservationSource:
    def __init__(self, client_factory, state_hz=10.0, image_hz=5.0, robot="",
                 clock=time.monotonic):
        """client_factory() must return a connected client (setup() already called)."""
        self._factory = client_factory
        self.state_hz = state_hz
        self.image_hz = image_hz
        self.robot = robot
        self._clock = clock
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._client = None
        self._last_image_t = None
        self._last_ok_t = None
        self._rate = 0.0
        self._seq = 0
        self._snapshot = None
        self._images = {}
        self._camera_meta = []
        self._cameras_unavailable = []
        self._connected = False
        self._last_error = None

    # ---- polling -------------------------------------------------------

    def poll_once(self):
        """Fetch one observation and update the cache. Raises on client errors."""
        if self._client is None:
            self._client = self._factory()
        now = self._clock()
        want_images = self.image_hz > 0 and (
            self._last_image_t is None or now - self._last_image_t >= 1.0 / self.image_hz)
        obs = self._client.get_observation(include_images=want_images, include_states=True)
        if want_images:
            self._last_image_t = now
        self._update(obs or {}, want_images, now)

    def _update(self, obs, with_images, now):
        images, meta, missing = {}, [], []
        if with_images:
            for name, img in (obs.get("images") or {}).items():
                if img is None:
                    missing.append(name)
                    continue
                try:
                    images[name] = image_for_http(img)
                except (KeyError, ValueError, TypeError) as exc:
                    log.warning("cannot convert image %s: %s", name, exc)
                    missing.append(name)
                    continue
                meta.append({"name": name, **{k: img.get(k) for k in IMAGE_META_KEYS}})

        states = sanitize(obs.get("states") or {})
        for fault in states.get("faults") or []:
            # 64-bit codes exceed JS number precision; send as text.
            if isinstance(fault, dict) and isinstance(fault.get("fault_code"), int):
                fault["fault_code"] = str(fault["fault_code"])

        with self._lock:
            if with_images:
                self._images = images
                self._camera_meta = sanitize(meta)
                self._cameras_unavailable = missing
            if self._last_ok_t is not None and now > self._last_ok_t:
                inst = 1.0 / (now - self._last_ok_t)
                self._rate = inst if self._rate == 0 else 0.8 * self._rate + 0.2 * inst
            self._last_ok_t = now
            self._seq += 1
            self._snapshot = {
                "seq": self._seq,
                "protocol_version": obs.get("protocol_version"),
                "timestamps": sanitize(obs.get("timestamps") or {}),
                "camera_params": sanitize(obs.get("camera_params") or {}),
                "states": states,
                "cameras": self._camera_meta,
                "cameras_unavailable": self._cameras_unavailable,
            }
            self._connected = True
            self._last_error = None

    def _drop_client(self, exc):
        with self._lock:
            self._connected = False
            self._last_error = f"{type(exc).__name__}: {exc}"
        if self._client is not None:
            try:
                self._client.close()
            except Exception:  # closing a broken connection may fail; ignore
                pass
        self._client = None

    def _run(self):
        period = 1.0 / self.state_hz
        backoff = 1.0
        while not self._stop.is_set():
            start = self._clock()
            try:
                self.poll_once()
                backoff = 1.0
            except Exception as exc:  # any client/network error: reconnect later
                log.warning("observation fetch failed: %s", exc)
                self._drop_client(exc)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 5.0)
                continue
            self._stop.wait(max(0.0, period - (self._clock() - start)))

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="observation-source", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    # ---- accessors (thread-safe) ----------------------------------------

    @property
    def seq(self):
        with self._lock:
            return self._seq

    def snapshot(self):
        with self._lock:
            return self._snapshot

    def image(self, name):
        with self._lock:
            return self._images.get(name)

    def status(self):
        with self._lock:
            age = None if self._last_ok_t is None else self._clock() - self._last_ok_t
            return {
                "robot": self.robot,
                "connected": self._connected,
                "last_error": self._last_error,
                "samples": self._seq,
                "state_hz_target": self.state_hz,
                "image_hz_target": self.image_hz,
                "state_hz_measured": round(self._rate, 2),
                "last_sample_age_s": None if age is None else round(age, 3),
            }
