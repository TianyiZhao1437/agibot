import copy

import pytest

import left_arm_raise as lar

START_LEFT = [1.8753, -1.2355, -1.2078, -1.7181, 0.3206, -0.0812, -0.2245]
START_RIGHT = [-1.87, -1.23, 1.20, -1.71, -0.32, 0.08, 0.22]
POS = [0.2698, 0.1612, 0.9037]
QUAT = [0.6689, -0.4252, 0.6078, 0.0479]


def make_states():
    return {
        "arm_joint_states": START_LEFT + START_RIGHT,
        "arm_velocity": [0.0] * 14,
        "end_pose": {"base_link": {"left_arm": {"position": list(POS), "orientation": list(QUAT)}}},
        "err_code": [0],
        "faults": [],
    }


class FakeEnv:
    """Simulates blocking actions on the state. Other motion methods fail the test."""

    def __init__(self, states, raise_ok=True, raise_moves=True, return_ok=True):
        self.states = states
        self.actions = []
        self.raise_ok, self.raise_moves, self.return_ok = raise_ok, raise_moves, return_ok

    def get_observation(self, include_images=True, include_states=True):
        return {"states": copy.deepcopy(self.states)}

    def execute_blocking_action(self, action):
        self.actions.append(copy.deepcopy(action))
        arm = action["left_arm"]
        if arm["kind"] == "ABS_POSE":
            if self.raise_moves:
                self.states["end_pose"]["base_link"]["left_arm"]["position"] = arm["values"][:3]
                self.states["arm_joint_states"][1] += 0.2  # joints change when raised
            return self.raise_ok
        self.states["arm_joint_states"][:7] = list(arm["values"])
        self.states["end_pose"]["base_link"]["left_arm"]["position"] = list(POS)
        return self.return_ok

    def __getattr__(self, name):
        raise AssertionError(f"script must not call {name}")


def run(env, **kw):
    kw.setdefault("confirm", lambda _: "yes")
    kw.setdefault("log", lambda *_: None)
    kw.setdefault("sleep", lambda _: None)
    return lar.run(env, **kw)


def test_dry_run_sends_nothing():
    env = FakeEnv(make_states())
    assert run(env, execute=False)
    assert env.actions == []


def test_execute_raises_then_returns():
    env = FakeEnv(make_states())
    assert run(env, lift=0.05, speed=0.3, execute=True)
    up, back = env.actions

    assert up["move_type"] == "INTERP_CARTESIAN_SPACE"
    assert up["left_arm"]["kind"] == "ABS_POSE"
    x, y, z, *q = up["left_arm"]["values"]
    assert (x, y) == (POS[0], POS[1])
    assert z == pytest.approx(POS[2] + 0.05)
    assert q == QUAT

    assert back["move_type"] == "INTERP_JOINT_SPACE"
    assert back["left_arm"] == {"kind": "ABS_JOINT", "values": START_LEFT}

    for action in (up, back):
        assert action["speed"] == 0.3
        assert action["enable_self_collision"] and action["enable_env_collision"]
        assert not {"right_arm", "waist", "head", "left_effector", "right_effector"} & action.keys()


def test_confirm_not_yes_sends_nothing():
    env = FakeEnv(make_states())
    assert not run(env, execute=True, confirm=lambda _: "y")
    assert env.actions == []


@pytest.mark.parametrize("mutate, message", [
    (lambda s: s.update(err_code=[48]), "err_code"),
    (lambda s: s.update(faults=[{"description": "x"}]), "fault"),
    (lambda s: s["arm_velocity"].__setitem__(0, 0.5), "moving"),
    (lambda s: s["arm_joint_states"].__setitem__(3, 1.0), "limit"),
    (lambda s: s.pop("end_pose"), "missing"),
])
def test_preflight_blocks_motion(mutate, message):
    states = make_states()
    mutate(states)
    assert any(message in p for p in lar.preflight(states))
    env = FakeEnv(states)
    assert not run(env, execute=True)
    assert env.actions == []


def test_right_arm_motion_does_not_block():
    states = make_states()
    states["arm_velocity"][10] = 0.5
    assert lar.preflight(states) == []


@pytest.mark.parametrize("lift, speed", [(0.0, 0.3), (0.2, 0.3), (-0.05, 0.3), (0.05, 0.0), (0.05, 1.0)])
def test_rejects_unsafe_args(lift, speed):
    env = FakeEnv(make_states())
    with pytest.raises(ValueError):
        run(env, lift=lift, speed=speed, execute=True)
    assert env.actions == []


def test_failed_raise_without_motion_stops():
    env = FakeEnv(make_states(), raise_ok=False, raise_moves=False)
    assert not run(env, execute=True)
    assert len(env.actions) == 1


def test_failed_raise_after_partial_motion_returns():
    env = FakeEnv(make_states(), raise_ok=False, raise_moves=True)
    assert not run(env, execute=True)
    assert [a["move_type"] for a in env.actions] == ["INTERP_CARTESIAN_SPACE", "INTERP_JOINT_SPACE"]
    assert env.states["arm_joint_states"][:7] == START_LEFT


def test_failed_return_reports_not_ok():
    env = FakeEnv(make_states(), return_ok=False)
    assert not run(env, execute=True)
