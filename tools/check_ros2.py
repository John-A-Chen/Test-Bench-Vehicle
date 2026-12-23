"""Check the exported vehicle without needing ROS: python tools/check_ros2.py  (needs numpy)

Reads the finished URDF, turns the steering from lock to lock and makes sure the tie rods stay attached.
"""
import math, os, struct, sys
import xml.etree.ElementTree as ET
import numpy as np

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ros2", "test_bench_vehicle_description")
sys.path.insert(0, os.path.join(PKG, "scripts"))
import steering

nums = lambda s: np.array(s.split(), float)


def turn(axis, a):
    x, y, z = axis
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def poses(root, q):
    """Pose of every link for joint positions q."""
    out, joints = {"base_footprint": np.eye(4)}, list(root.iter("joint"))
    while joints:
        rest = []
        for j in joints:
            parent = j.find("parent").get("link")
            if parent not in out:
                rest.append(j)
                continue
            T, M = np.eye(4), np.eye(4)
            r, p, y = nums(j.find("origin").get("rpy"))
            T[:3, :3] = turn((0, 0, 1), y) @ turn((0, 1, 0), p) @ turn((1, 0, 0), r)
            T[:3, 3] = nums(j.find("origin").get("xyz"))
            if j.get("type") != "fixed":
                M[:3, :3] = turn(nums(j.find("axis").get("xyz")), q.get(j.get("name"), 0))
            out[j.find("child").get("link")] = out[parent] @ T @ M
        if len(rest) == len(joints):
            sys.exit("joints that connect to nothing: " + ", ".join(j.get("name") for j in rest))
        joints = rest
    return out


def main():
    root = ET.parse(os.path.join(PKG, "urdf", "test_bench_vehicle.urdf")).getroot()
    links = {l.get("name"): l for l in root.iter("link")}
    children = [j.find("child").get("link") for j in root.iter("joint")]
    assert len(set(children)) == len(children) == len(links) - 1, "the links don't form one tree"
    total = 0
    for name, l in links.items():
        for m in l.iter("mesh"):
            f = os.path.join(PKG, "meshes", os.path.basename(m.get("filename")))
            n, = struct.unpack("<I", open(f, "rb").read(84)[80:])
            assert os.path.getsize(f) == 84 + 50 * n and n, f
        if l.find("inertial") is not None:
            a = {k: float(v) for k, v in l.find("inertial/inertia").attrib.items()}
            e = np.linalg.eigvalsh([[a["ixx"], a["ixy"], a["ixz"]], [a["ixy"], a["iyy"], a["iyz"]], [a["ixz"], a["iyz"], a["izz"]]])
            m = float(l.find("inertial/mass").get("value"))
            assert m > 0 and e[0] > 0 and e[0] + e[1] >= e[2] * .999, f"{name}: impossible mass or inertia"
            total += m
    v = steering.load(os.path.join(PKG, "config", "vehicle.json"))
    assert abs(total - v["mass_kg"]) < .02, "the URDF and vehicle.json disagree on the weight"
    limits = {j.get("name"): (float(j.find("limit").get("lower")), float(j.find("limit").get("upper"))) for j in root.iter("joint") if j.get("type") == "revolute"}
    s, worst = v["steering"], 0
    for i in range(-100, 101):
        q = steering.solve(v, s["servo_limit"] * i / 100)
        for k, x in q.items():
            assert limits[k][0] <= x <= limits[k][1], f"{k} leaves its limits"
        T = poses(root, q)
        for side in ("left", "right"):
            a, rod = s[side]["arm"], s[side]
            on_wheel = T[f"{side}_knuckle"] @ [*a, 0, 1]
            on_rod = T[f"{side}_tie_rod"] @ [rod["rod"] * math.cos(rod["rod_angle"]), rod["rod"] * math.sin(rod["rod_angle"]), 0, 1]
            worst = max(worst, np.linalg.norm((on_wheel - on_rod)[:3]))
    straight = steering.solve(v, 0)
    assert all(abs(x) < 1e-3 for x in straight.values()), "the wheels aren't straight at zero"
    T = poses(root, straight)
    for w in ("left_wheel", "right_wheel"):
        assert abs(T[w][2, 3] - v["wheel_radius_m"]) < .002, f"{w} isn't on the ground"
    left, right = (math.degrees(steering.solve(v, s["servo_limit"])[f"{k}_steer_joint"]) for k in ("left", "right"))
    print(f"{len(links)} links, {len(children)} joints, {total:.2f} kg. Largest tie-rod gap lock to lock: {worst*1000:.4f} mm. Full left: inner wheel {left:.1f}, outer {right:.1f} deg")
    assert worst < 1e-4, "the tie rods come apart"
    assert left > right > 0, "the inner wheel should turn more"


if __name__ == "__main__":
    main()
