"""How far each front wheel turns for a given servo angle, from the real linkage.

Positions come from config/vehicle.json, in metres from the rear axle: x forwards, y left.
Positive angles turn left (anticlockwise from above).
"""
import json
import math


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _turn(p, a):
    c, s = math.cos(a), math.sin(a)
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def _wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def solve(v, servo):
    """Joint positions for a servo angle in radians, held inside the servo's range."""
    s = v["steering"]
    servo = min(max(servo, -s["servo_limit"]), s["servo_limit"])
    # the horn points backwards, so it swings the opposite way to the wheels
    arm = _turn(s["horn_arm"], -servo)
    pin = (s["servo"][0] + arm[0], s["servo"][1] + arm[1])
    out = {"servo_joint": servo}
    for side in ("left", "right"):
        k, a, rod = s[side]["kingpin"], s[side]["arm"], s[side]["rod"]
        dx, dy = pin[0] - k[0], pin[1] - k[1]
        d, r = math.hypot(dx, dy), math.hypot(*a)
        bend = math.acos((r * r + d * d - rod * rod) / (2 * r * d))
        way = 1 if side == "left" else -1
        steer = _wrap(math.atan2(dy, dx) + way * bend - math.atan2(a[1], a[0]))
        tip = _turn(a, steer)
        now = math.atan2(k[1] + tip[1] - pin[1], k[0] + tip[0] - pin[0])
        out[f"{side}_steer_joint"] = steer
        out[f"{side}_tie_rod_joint"] = _wrap(now - s[side]["rod_angle"] + servo)
    return out
