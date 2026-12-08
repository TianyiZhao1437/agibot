# corobot-client-cpp Python Client

`corobot-client-cpp` provides a synchronous Python client for RemoteEnv Server.
It talks to the server through WebSocket + msgpack RPC and exposes observation,
action, motion-control, dual-arm impedance, and skill request/response helpers.

## Quick Start

```python
from corobot_client_cpp.remote_env_client import RemoteEnvClient

env = RemoteEnvClient(host="127.0.0.1", port=8891)
env.setup()

obs = env.get_observation(include_images=False, include_states=True)
print(obs["timestamps"]["states"])

env.close()
```

## Observation APIs

`get_observation()` returns the latest standard 30Hz bundle observation
immediately. It does not guarantee that the returned frame is newer than the
previous call.

`get_observation_low_delay()` returns the latest 100Hz low-delay bundle
observation. It defaults to `include_images=False` because image transfer and
decoding can dominate low-latency loops.

`get_next_observation(after_timestamp_ns, timeout_ms, ...)` is a long-poll API.
The server returns only when the latest observation has
`timestamps["states"] > after_timestamp_ns`, or when `timeout_ms` expires.
`after_timestamp_ns` is a strict lower bound, not a nearest-target timestamp.

For new-frame streaming, prefer:

```python
for obs in env.observation_stream(include_images=False, include_states=True):
    ts = obs["timestamps"]["states"]
```

For roughly one sample every 100ms from a 30Hz source, use a threshold slightly
smaller than 100ms. Three 30Hz frames are about 100ms, and
`get_next_observation()` uses `timestamps["states"] > after_timestamp_ns`; passing
exactly `last_ts + 100_000_000` can slip to the fourth frame when timestamps
jitter around the boundary. A value like `95_000_000` is usually a better
three-frame lower bound:

```python
obs = env.get_observation(include_images=False)
last_ts = obs["timestamps"]["states"]

while True:
    result = env.get_next_observation(
        after_timestamp_ns=last_ts + 95_000_000,
        include_images=False,
        include_states=True,
    )
    if result.get("timeout"):
        continue
    obs = result["observation"]
    last_ts = obs["timestamps"]["states"]
```

## Action APIs

`execute_action(action, sleep_time=0.0)` sends a normal action request and
returns whether the server accepted or executed it successfully. Common action
fields include `timestamps`, `trajectory_reference_time`, `base_link`,
`left_arm`, `right_arm`, `left_effector`, `right_effector`, `head`, and `waist`.

Arm targets use `{"kind": str, "values": ...}`. Common arm `kind` values are:
`EEF_ABS` for absolute end-effector pose, `EEF_DELTA` for end-effector pose
delta, `JOINT_ABS` for absolute joint positions, `JOINT_DELTA` for joint deltas,
and `EEF_FORCE` for end-effector force control. Waist targets commonly use
`ABS_POSE` or `ABS_JOINT`.

`execute_point_action(action, sleep_time=0.0)` sends a `PointAction`. Its arm and
waist `kind` values follow the same conventions as above, but `values` is a
single target point instead of a list of trajectory points. Optional timing
fields are `lifetime` and `control_period`.

`execute_blocking_action(action)` asks the server to wait for action completion
before returning. Use it for script-style task execution, not high-frequency
control loops. Common `move_type` values are `INTERP_JOINT_SPACE` and
`INTERP_CARTESIAN_SPACE`; common target `kind` values include `ABS_JOINT`,
`ABS_POSE`, and `PASSIVE`, depending on the controlled part and server support.

`step(action, sleep_time=0.0)` is a convenience wrapper that calls
`execute_action()` and then returns `get_observation()`.

`reset(...)` builds a simple reset action from optional arm, gripper, head, and
waist targets, waits for its reference time, and returns the resulting
observation.

## Skill APIs

`get_last_skill_request(skill_name)` returns the latest cached skill request for
that skill name, or `None` on failure.

`publish_skill_response(response)` publishes a skill response. Typical fields
are `frame_id`, `timestamp_ns`, `result`, `uuid`, and `reason`.

`publish_skill_state(skill_name, state)` publishes a skill state. Typical state
fields are `timestamp_ns`, `state`, `seq`, and `detail`.

## Examples Included In The Wheel

The wheel installs this README and `examples/example_*.py` files under:

```text
share/corobot-client-cpp/
share/corobot-client-cpp/examples/
```

These examples are intentionally packaged so humans and agents can inspect the
supported request shapes after installing the wheel.
