"""Raise the left arm end effector a few cm, then return to the start joints.

Default is a dry run: reads the robot state, runs safety checks, prints the
plan, and sends nothing. Motion is sent only with --execute plus typing "yes".

Steps when executed:
  1. Cartesian move: left end effector +lift in base_link z, orientation kept.
  2. Joint move: left arm back to the joint angles recorded before step 1.
Only the left arm is commanded. Collision checks are on.

Usage:
    python script/left_arm_raise.py                     # dry run
    python script/left_arm_raise.py --execute           # move (asks to confirm)
    python script/left_arm_raise.py --lift 0.03 --speed 0.2 --execute

Stopping: Ctrl-C does not stop a motion already sent. Use the robot e-stop.
"""

import argparse
import time

DEFAULT_HOST = "172.16.27.90"
DEFAULT_PORT = 8891

DEFAULT_LIFT_M = 0.05
MAX_LIFT_M = 0.10
DEFAULT_SPEED = 0.3
MAX_SPEED = 0.5
ACTION_TIMEOUT_S = 15.0

MAX_START_VEL = 0.05      # rad/s, arm must be still before moving
JOINT_TOL = 0.02          # rad, arrival tolerance for the return move
LIMIT_MARGIN = 0.10       # rad, required distance from joint limits

# Left arm joint limits (rad), from G2_t2_crsB.urdf (the stricter of the G2 URDFs).
LEFT_ARM_LIMITS = [
    (-3.0718, 3.0718),
    (-2.0595, 2.0595),
    (-3.0718, 3.0718),
    (-2.4959, 1.0123),
    (-3.0718, 3.0718),
    (-1.0123, 1.0123),
    (-1.5359, 1.5359),
]


def left_joints(states):
    return list(states["arm_joint_states"][:7])


def right_joints(states):
    return list(states["arm_joint_states"][7:14])


def left_pose(states):
    pose = states["end_pose"]["base_link"]["left_arm"]
    return list(pose["position"]), list(pose["orientation"])


def max_abs_diff(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def preflight(states):
    """Return a list of problems. Empty list means safe to plan."""
    problems = []
    try:
        joints = left_joints(states)
        left_pose(states)
    except (KeyError, TypeError, IndexError):
        return ["missing left arm joint or end pose data"]
    if len(joints) != 7 or len(states["arm_joint_states"]) != 14:
        problems.append(f"expected 14 arm joints, got {len(states['arm_joint_states'])}")

    codes = [c for c in (states.get("err_code") or []) if c]
    if codes:
        problems.append(f"err_code not zero: {codes}")
    faults = states.get("faults") or []
    if faults:
        problems.append(f"{len(faults)} active fault(s), first: {faults[0].get('description')}")

    vel = states.get("arm_velocity")
    if vel and max(abs(v) for v in vel[:7]) > MAX_START_VEL:
        problems.append(f"left arm is moving (max |vel| {max(abs(v) for v in vel[:7]):.3f} rad/s)")

    for i, (q, (lo, hi)) in enumerate(zip(joints, LEFT_ARM_LIMITS), start=1):
        if q < lo + LIMIT_MARGIN or q > hi - LIMIT_MARGIN:
            problems.append(f"left joint {i} = {q:.3f} is within {LIMIT_MARGIN} rad of limit [{lo}, {hi}]")
    return problems


def _common(move_type, speed):
    return {
        "base_link": "base_link",
        "move_type": move_type,
        "speed": speed,
        "timeout": ACTION_TIMEOUT_S,
        "enable_env_collision": True,
        "enable_self_collision": True,
        "enable_com_check": False,
        "log_level": 2,
    }


def build_raise_action(states, lift, speed):
    position, orientation = left_pose(states)
    target = [position[0], position[1], position[2] + lift]
    action = _common("INTERP_CARTESIAN_SPACE", speed)
    action["left_arm"] = {"kind": "ABS_POSE", "values": target + orientation}
    return action


def build_return_action(start_joints, speed):
    action = _common("INTERP_JOINT_SPACE", speed)
    action["left_arm"] = {"kind": "ABS_JOINT", "values": list(start_joints)}
    return action


def validate_args(lift, speed):
    if not 0 < lift <= MAX_LIFT_M:
        raise ValueError(f"--lift must be in (0, {MAX_LIFT_M}] m, got {lift}")
    if not 0 < speed <= MAX_SPEED:
        raise ValueError(f"--speed must be in (0, {MAX_SPEED}], got {speed}")


def _states(env):
    return env.get_observation(include_images=False, include_states=True)["states"]


def _fmt(values, digits=4):
    return "[" + ", ".join(f"{v:.{digits}f}" for v in values) + "]"


def run(env, lift=DEFAULT_LIFT_M, speed=DEFAULT_SPEED, execute=False, hold_s=1.0,
        confirm=input, log=print, sleep=time.sleep):
    """Run the motion. Returns True on success (or a clean dry run)."""
    validate_args(lift, speed)

    states = _states(env)
    problems = preflight(states)
    if problems:
        log("Preflight FAILED, nothing sent:")
        for p in problems:
            log(f"  - {p}")
        return False

    start_joints = left_joints(states)
    start_right = right_joints(states)
    position, _ = left_pose(states)
    raise_action = build_raise_action(states, lift, speed)
    return_action = build_return_action(start_joints, speed)

    log("Preflight OK.")
    log(f"Left joints (rad):   {_fmt(start_joints)}")
    log(f"Left EE pos (m):     {_fmt(position)}  (base_link)")
    log(f"Step 1 raise:        z {position[2]:.4f} -> {position[2] + lift:.4f} m, "
        f"cartesian, speed {speed}")
    log(f"Step 2 return:       joints back to start, joint space, speed {speed}")
    log("Only left_arm is commanded. Collision checks on.")

    if not execute:
        log("Dry run: no motion sent. Add --execute to move.")
        return True

    answer = confirm("Area around the robot clear and e-stop in reach? Type 'yes' to move: ")
    if answer.strip().lower() != "yes":
        log("Cancelled, nothing sent.")
        return False

    log("Step 1: raising ...")
    raised = env.execute_blocking_action(raise_action)
    states = _states(env)
    z = left_pose(states)[0][2]
    log(f"Step 1 {'done' if raised else 'FAILED'}: z = {z:.4f} m (moved {z - position[2]:+.4f})")

    if not raised and max_abs_diff(left_joints(states), start_joints) <= JOINT_TOL:
        log("Arm did not move. Stopping.")
        return False

    if raised:
        sleep(hold_s)

    log("Step 2: returning to start joints ...")
    returned = env.execute_blocking_action(return_action)
    states = _states(env)
    err = max_abs_diff(left_joints(states), start_joints)
    right_drift = max_abs_diff(right_joints(states), start_right)
    log(f"Step 2 {'done' if returned else 'FAILED'}: max joint error {err:.4f} rad, "
        f"right arm drift {right_drift:.4f} rad")

    ok = raised and returned and err <= JOINT_TOL
    log("Result: OK" if ok else "Result: NOT OK, check the robot before retrying.")
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--lift", type=float, default=DEFAULT_LIFT_M,
                        help=f"raise height in m (max {MAX_LIFT_M})")
    parser.add_argument("--speed", type=float, default=DEFAULT_SPEED,
                        help=f"trajectory speed ratio (max {MAX_SPEED})")
    parser.add_argument("--hold", type=float, default=1.0, help="pause at top, s")
    parser.add_argument("--execute", action="store_true", help="actually move the robot")
    args = parser.parse_args()
    try:
        validate_args(args.lift, args.speed)
    except ValueError as exc:
        parser.error(str(exc))

    from corobot_client_cpp.remote_env_client import RemoteEnvClient

    # Blocking actions return only after motion ends, so the RPC timeout must exceed it.
    env = RemoteEnvClient(host=args.host, port=args.port, rpc_timeout=ACTION_TIMEOUT_S + 10)
    env.setup()
    try:
        ok = run(env, args.lift, args.speed, args.execute, args.hold)
    finally:
        env.close()
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
