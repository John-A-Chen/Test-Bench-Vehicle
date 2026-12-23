"""Build ros2/test_bench_vehicle_description from Chassis7.SLDASM.

Run on Windows with SolidWorks installed:  python tools/export_ros2.py   (about 7 minutes)
The assembly is opened read-only and never saved. Needs numpy, scipy and pywin32.

ROS axes: x forwards, y left, z up. base_link is the middle of the rear axle.
"""
import json, math, os, struct, sys
import numpy as np
from scipy.spatial import ConvexHull

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "ros2", "test_bench_vehicle_description")
CAR = os.path.join(ROOT, "cad", "assemblies", "custom", "Chassis7.SLDASM")
sys.path.insert(0, os.path.join(PKG, "scripts"))
import steering

TO_ROS = np.array([[0, 0, -1], [-1, 0, 0], [0, 1, 0]], float)  # SolidWorks axes to ROS axes
COLOUR = {"wood": (.83, .69, .47, 1), "aluminium": (.75, .76, .78, 1), "steel": (.55, .56, .58, 1), "black": (.13, .13, .14, 1),
          "printed": (.3, .32, .36, 1), "tyre": (.1, .1, .1, 1), "clear": (.86, .9, .93, 1)}

# The materials saved in the CAD can't be used for weight: most parts have none, and the steering
# knuckles are set to copper. First match wins. A density is in kg/m3 and assumes a solid part.
PARTS = [  # (file name starts with, colour, density, where the number comes from)
    (("ChassisBase", "chassis plate", "rear wishbone", "rearplate", "bottom", "backPlate", "Wheel Mounts"), "wood", 600, "plywood, typical density"),
    (("AlExtru", "SERVO ARM"), "aluminium", 2700, "aluminium"),
    (("3CornerJoint", "90Joint", "Tjoint"), "black", 1310, "PBT, as set in the CAD"),
    (("6mmrodd", "Newrod", "AST_Bearing", "prevailing", "oval", "hex", "formed", "flat washer", "socket", "instrument", "pan head"), "steel", 7850, "steel"),
    (("ASSI - Front",), "clear", 1190, "acrylic, as set in the CAD"),
    (("ASSI",), "black", 1050, "ABS, as set in the CAD"),
    (("3Drib", "backwishbone", "bearing holder", "Bearing Mount", "motormount", "ServoMount", "New Knuckle", "PinionGear", "Linkage End", "End"), "printed", 1240, "solid PLA, assumed"),
]
# Bought parts, weighed as one piece (kg)
WHOLE = {"wheel": (.50, "guess for a 150 mm rubber wheel with a steel centre: weigh one"),
         "motor": (.465, "goBILDA page for the 5204 version, which has the same gearbox and 80 mm shaft"),
         "servo": (.0607, "Core Electronics page for the FeeTech FS5109M"),
         "camera": (.229, "Stereolabs ZED 2i datasheet")}
# goBILDA 50.9:1 motor at 12 V, no load and stalled. The two printed gears are the same size, so 1:1 to the axle.
MOTOR_RAD_S, MOTOR_NM = 117 * 2 * math.pi / 60, 6.7
INSIDE_MOTOR = ("Magnets", "Core", "Fan", "PCB", "Pin.", "OD.", "IR.", "Plastic", "Steel.", "5103 Gearbox Bearing", "5103 Gearbox Barrel Screw", "99461A915")


def read_solidworks():
    """[(component name, part file, configuration, 4x4 pose)], {(file, cfg): triangles}, all in metres."""
    import pythoncom
    import win32com.client as w
    ref = lambda: w.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    sw = w.dynamic.Dispatch(w.Dispatch("SldWorks.Application")._oleobj_)
    sw.Visible = True
    doc = sw.OpenDoc6(CAR, 2, 1 | 2, "", ref(), ref())  # silent, read-only
    if doc is None:
        sys.exit("SolidWorks could not open " + CAR)
    parts, shapes = [], {}
    for c in doc.GetComponents(False):
        path = c.GetPathName
        if c.GetSuppression2 == 0 or not path.lower().endswith(".sldprt"):
            continue
        a, pose = c.Transform2.ArrayData, np.eye(4)
        pose[:3, :3], pose[:3, 3] = np.array(a[:9]).reshape(3, 3).T, a[9:12]
        key = (os.path.basename(path)[:-7], c.ReferencedConfiguration)
        if key not in shapes:
            tri = [f.GetTessTriangles(True) for b in c.GetBodies2(0) or [] for f in w.dynamic.Dispatch(b._oleobj_).GetFaces()]
            shapes[key] = np.concatenate([np.array(t, float).reshape(-1, 3, 3) for t in tri if t])
        parts.append((c.Name2, *key, pose))
    return parts, shapes


def about(name, stem):
    """(link, colour, density or whole-part name)"""
    last = name.rsplit("/", 1)[-1]
    front = name.startswith("Frontside")
    if stem.startswith("Rueda"):
        return ("left_wheel" if last.endswith("-2") else "right_wheel") if front else "rear_axle", "tyre", "wheel"
    if "5304" in name:
        return "chassis", "steel", "motor"
    if stem.startswith("FeeTech"):
        return "chassis", "black", "servo"
    if name.startswith("ZED2i"):
        return "camera", "black", "camera"
    colour, density = next((c, d) for starts, c, d, _ in PARTS if stem.startswith(starts))
    link = "chassis"
    if front and last in ("New Knuckle Left-1", "6mmrodd-2"):
        link = "left_knuckle"
    elif front and last in ("New Knuckle Right-1", "6mmrodd-1"):
        link = "right_knuckle"
    elif last in ("End-3", "Newrod-2", "Linkage End B-1"):
        link = "left_tie_rod"
    elif last in ("End-2", "Newrod-1", "Linkage End A-1"):
        link = "right_tie_rod"
    elif stem.startswith("SERVO ARM"):
        link = "servo_horn"
    elif name.startswith("Backside") and (last == "6mmrodd-1" or last == "PinionGear-1"):
        link = "rear_axle"
    return link, colour, density


def mass_of(tri, density):
    """Mass, centre and inertia about the centre of a closed mesh."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    six = np.einsum("ij,ij->i", a, np.cross(b, c))
    vol = six.sum() / 6
    centre = ((a + b + c) * six[:, None]).sum(0) / 24 / vol
    s = a + b + c
    second = sum(np.einsum("i,ij,ik->jk", six, v, v) for v in (a, b, c, s)) / 120
    second -= vol * np.outer(centre, centre)
    return np.array([density * vol]), centre, density * (np.trace(second) * np.eye(3) - second)


def join(ms):
    m = sum(x[0][0] for x in ms)
    com = sum(x[0][0] * x[1] for x in ms) / m
    I = sum(x[2] + x[0][0] * (np.dot(x[1] - com, x[1] - com) * np.eye(3) - np.outer(x[1] - com, x[1] - com)) for x in ms)
    return np.array([m]), com, I


def lighter(tri, step):
    """Drop detail smaller than `step` (looks only)."""
    q = np.round(tri / step).astype(np.int64)
    keep = (q[:, 0] != q[:, 1]).any(1) & (q[:, 1] != q[:, 2]).any(1) & (q[:, 0] != q[:, 2]).any(1)
    q = q[keep]
    _, i = np.unique(np.sort(q.view([("", np.int64)] * 3).reshape(-1, 3), axis=1).view(np.int64).reshape(len(q), 9), axis=0, return_index=True)
    return q[np.sort(i)] * step


def write_stl(name, tri):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    rec = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(os.path.join(PKG, "meshes", name), "wb") as f:
        f.write(b"test_bench_vehicle".ljust(80) + struct.pack("<I", len(tri)) + rec.tobytes())


def hull(tri):
    pts = tri.reshape(-1, 3)
    h = ConvexHull(pts)
    out, mid = pts[h.simplices], pts.mean(0)
    flip = np.einsum("ij,ij->i", np.cross(out[:, 1] - out[:, 0], out[:, 2] - out[:, 0]), out[:, 0] - mid) < 0
    out[flip] = out[flip][:, ::-1]
    return out


vec = lambda v: " ".join(f"{0 if abs(x) < 1e-9 else x:.6g}" for x in v)


def build(parts, shapes):
    os.makedirs(os.path.join(PKG, "meshes"), exist_ok=True)
    for old in os.listdir(os.path.join(PKG, "meshes")):
        if old.endswith(".stl"):
            os.remove(os.path.join(PKG, "meshes", old))
    # "PreviewCfg" is unsized Toolbox hardware: nuts 60 mm wide that aren't on the real car
    skipped = [n for n, _, cfg, _ in parts if cfg == "PreviewCfg"]
    placed = []
    for n, stem, cfg, pose in parts:
        if cfg != "PreviewCfg":
            t = shapes[stem, cfg]
            placed.append((n, stem, (t @ pose[:3, :3].T + pose[:3, 3]) @ TO_ROS.T, TO_ROS @ pose[:3, 3]))
    middle = lambda test: (lambda t: (t.min((0, 1)) + t.max((0, 1))) / 2)(np.concatenate([t for n, s, t, _ in placed if test(n, s)]))
    rear = middle(lambda n, s: n.startswith("Backside") and s.startswith("Rueda"))
    placed = [(n, s, t - rear, p - rear) for n, s, t, p in placed]
    find = lambda ends: middle(lambda n, s: n.endswith(ends))
    lw, rw = find("Frontside-1/" + next(s for _, s, _, _ in placed if s.startswith("Rueda")) + "-2"), find("Frontside-1/" + next(s for _, s, _, _ in placed if s.startswith("Rueda")) + "-1")
    wheel = next(t for n, s, t, _ in placed if s.startswith("Rueda"))
    radius, width = float(np.ptp(wheel[..., 2])) / 2, float(np.ptp(wheel[..., 1]))

    # steering pins, from the CAD (SolidWorks x and z in mm)
    cad = lambda x, z: np.array([-z / 1000 - rear[0], -x / 1000 - rear[1]])
    servo, pin = cad(356.35, 399.5), cad(356.35, 423.5)
    king = {"left": cad(142.3, 399.7), "right": cad(570.4, 399.7)}
    tip = {"left": cad(126.0, 337.3), "right": cad(586.7, 337.3)}
    steer = {"servo": servo.tolist(), "horn_arm": (pin - servo).tolist(), "servo_limit": math.radians(60)}
    for s in king:
        d = tip[s] - pin
        steer[s] = {"kingpin": king[s].tolist(), "arm": (tip[s] - king[s]).tolist(), "rod": float(np.hypot(*d)), "rod_angle": float(math.atan2(d[1], d[0]))}

    origin = {"chassis": np.zeros(3), "rear_axle": np.zeros(3), "camera": middle(lambda n, s: n.startswith("ZED2i")),
              "servo_horn": np.array([*servo, 0]), "left_wheel": lw, "right_wheel": rw}
    for s in king:
        origin[f"{s}_knuckle"], origin[f"{s}_tie_rod"] = np.array([*king[s], 0]), np.array([*pin, 0])

    groups, weights = {k: [] for k in origin}, {}
    for n, stem, t, _ in placed:
        link, colour, density = about(n, stem)
        groups[link].append((n, stem, colour, density, t - origin[link]))
    out = ['<?xml version="1.0"?>', "<!-- Made by tools/export_ros2.py from Chassis7.SLDASM. Edit that, not this. -->", '<robot name="test_bench_vehicle">']
    out += [f'  <material name="{k}"><color rgba="{" ".join(map(str, v))}"/></material>' for k, v in COLOUR.items()]
    out.append('  <link name="base_footprint"/>')
    mesh = lambda f: f'<geometry><mesh filename="package://test_bench_vehicle_description/meshes/{f}"/></geometry>'
    total = []
    for link, items in groups.items():
        ms, whole = [], {}
        for n, stem, colour, density, t in items:
            if isinstance(density, str):
                key = (density, n if density == "wheel" else "")
                whole.setdefault(key, []).append(t)
                continue
            ms.append(mass_of(t, density))
            why = next(w for starts, _, _, w in PARTS if stem.startswith(starts))
            weights[why] = weights.get(why, 0) + ms[-1][0][0]
        for (kind, _), ts in whole.items():  # spread a bought part's known weight over its outer shape
            t = hull(np.concatenate(ts))
            m = mass_of(t, 1)
            f = WHOLE[kind][0] / m[0][0]
            ms.append((m[0] * f, m[1], m[2] * f))
            why = f"{kind}: {WHOLE[kind][1]}"
            weights[why] = weights.get(why, 0) + WHOLE[kind][0]
        m, com, I = join(ms)
        total.append((m, com + origin[link], I))
        o = [f'  <link name="{link}">', f'    <inertial><origin xyz="{vec(com)}"/><mass value="{m[0]:.5g}"/><inertia ixx="{I[0,0]:.5g}" ixy="{I[0,1]:.5g}" ixz="{I[0,2]:.5g}" iyy="{I[1,1]:.5g}" iyz="{I[1,2]:.5g}" izz="{I[2,2]:.5g}"/></inertial>']
        for colour in dict.fromkeys(i[2] for i in items):
            ts = []
            for n, stem, c, _, t in items:
                if c == colour and not (stem.startswith(INSIDE_MOTOR) and "5304" in n):
                    small = np.ptp(t, axis=(0, 1)).max() < .08
                    ts.append(lighter(t, .001 if small and len(t) > 300 else .0005) if len(t) > 300 else t)
            write_stl(f"{link}_{colour}.stl", np.concatenate(ts))
            o.append(f'    <visual>{mesh(f"{link}_{colour}.stl")}<material name="{colour}"/></visual>')
        cylinder = lambda y=0: o.append(f'    <collision><origin xyz="0 {y:.6g} 0" rpy="1.5707963 0 0"/><geometry><cylinder radius="{radius:.5g}" length="{width:.5g}"/></geometry></collision>')
        if link.endswith("wheel"):
            cylinder()
        elif link == "rear_axle":
            for n, stem, _, _, t in items:
                if stem.startswith("Rueda"):
                    cylinder((t[..., 1].min() + t[..., 1].max()) / 2)
        elif link in ("chassis", "camera"):
            sets = {"body": items} if link == "camera" else {
                "base": [i for i in items if i[1].startswith("ChassisBase")],
                "frame": [i for i in items if i[0].startswith("Frame-1") and i[4][..., 2].max() < .125],
                "mast": [i for i in items if i[0].startswith("Frame-1") and i[4][..., 2].max() >= .125]}
            for k, its in sets.items():
                write_stl(f"{link}_{k}_collision.stl", hull(np.concatenate([i[4] for i in its])))
                o.append(f'    <collision>{mesh(f"{link}_{k}_collision.stl")}</collision>')
        out += o + ["  </link>"]

    def joint(name, kind, parent, child, xyz=(0, 0, 0), axis=None, limit=None, rpy="0 0 0"):
        o = [f'  <joint name="{name}" type="{kind}">', f'    <parent link="{parent}"/><child link="{child}"/>', f'    <origin xyz="{vec(xyz)}" rpy="{rpy}"/>']
        if axis:
            o.append(f'    <axis xyz="{axis}"/>')
        if kind == "continuous" and limit:
            o.append(f'    <limit effort="{limit[0]}" velocity="{limit[1]:.4g}"/>')
        elif limit:
            o.append(f'    <limit lower="{limit[0]:.5g}" upper="{limit[1]:.5g}" effort="{limit[2]}" velocity="{limit[3]}"/><dynamics damping="{limit[4]}"/>')
        out.extend(o + ["  </joint>"])

    vehicle = {"steering": steer}
    sweep = [steering.solve(vehicle, steer["servo_limit"] * i / 100) for i in range(-100, 101)]
    span = lambda k: (min(a[k] for a in sweep) - .002, max(a[k] for a in sweep) + .002)
    joint("base_joint", "fixed", "base_footprint", "base_link", (0, 0, radius))
    out.append('  <link name="base_link"/>')
    joint("chassis_joint", "fixed", "base_link", "chassis")
    joint("rear_axle_joint", "continuous", "chassis", "rear_axle", axis="0 1 0", limit=(MOTOR_NM, MOTOR_RAD_S))
    joint("servo_joint", "revolute", "chassis", "servo_horn", origin["servo_horn"], "0 0 -1", (*span("servo_joint"), 1.0, 6.5, .001))
    for s in ("left", "right"):
        joint(f"{s}_steer_joint", "revolute", "chassis", f"{s}_knuckle", origin[f"{s}_knuckle"], "0 0 1", (*span(f"{s}_steer_joint"), 3, 3, .01))
        joint(f"{s}_wheel_joint", "continuous", f"{s}_knuckle", f"{s}_wheel", origin[f"{s}_wheel"] - origin[f"{s}_knuckle"], "0 1 0")
        joint(f"{s}_tie_rod_joint", "revolute", "servo_horn", f"{s}_tie_rod", origin[f"{s}_tie_rod"] - origin["servo_horn"], "0 0 1", (*span(f"{s}_tie_rod_joint"), 1, 7, .001))
    joint("camera_joint", "fixed", "chassis", "camera", origin["camera"])
    out.append('  <link name="camera_optical"/>')
    joint("camera_optical_joint", "fixed", "camera", "camera_optical", rpy="-1.5707963 0 -1.5707963")
    out.append("</robot>")
    save = lambda path, text: open(os.path.join(PKG, *path.split("/")), "w", encoding="utf-8", newline="\n").write(text)
    save("urdf/test_bench_vehicle.urdf", "\n".join(out) + "\n")

    m, com, I = join(total)
    everything = np.concatenate([t for _, _, t, _ in placed])
    base, full = float((lw[0] + rw[0]) / 2), sweep[-1]
    size = lambda key: float(np.ptp(next(t for n, _, t, _ in placed if n.endswith(key))[..., 2]))
    rw_y = [float((t[..., 1].min() + t[..., 1].max()) / 2) for n, s, t, _ in placed if s.startswith("Rueda") and n.startswith("Backside")]
    share = float(com[0] / base)
    vehicle.update({
        "mass_kg": round(float(m[0]), 2), "centre_of_mass_m": [round(float(x), 4) for x in com + [0, 0, radius]],
        "inertia_about_centre_kgm2": {"roll": round(float(I[0, 0]), 4), "pitch": round(float(I[1, 1]), 4), "yaw": round(float(I[2, 2]), 4)},
        "weight_on_front_wheels": round(share, 3), "wheelbase_m": round(base, 4), "front_track_m": round(float(lw[1] - rw[1]), 4),
        "rear_track_m": round(max(rw_y) - min(rw_y), 4), "wheel_radius_m": round(radius, 4), "wheel_width_m": round(width, 4),
        "size_m": [round(float(x), 3) for x in np.ptp(everything, axis=(0, 1))],
        "steer_at_full_left_deg": {s: round(math.degrees(full[f"{s}_steer_joint"]), 1) for s in king},
        "top_speed_mps": round(MOTOR_RAD_S * radius, 2), "motor_stall_torque_nm": MOTOR_NM,
        "gear_diameters_m": {"motor": round(size("PinionGear-2"), 4), "axle": round(size("PinionGear-1"), 4)},
        "weight_by_material_kg": {k: round(float(v), 3) for k, v in sorted(weights.items(), key=lambda x: -x[1])},
        "not_included": f"battery, computer, wiring and other electronics (not in the CAD); {len(skipped)} unsized fasteners"})
    save("config/vehicle.json", json.dumps(vehicle, indent=1) + "\n")
    lim = steer["servo_limit"]
    save("urdf/controls.urdf", f'''<?xml version="1.0"?>
<robot name="vehicle_controls">
  <link name="base_link"/><link name="servo"/><link name="axle"/>
  <joint name="servo_joint" type="revolute"><parent link="base_link"/><child link="servo"/><axis xyz="0 0 1"/><limit lower="{-lim:.5g}" upper="{lim:.5g}" effort="1" velocity="6.5"/></joint>
  <joint name="rear_axle_joint" type="continuous"><parent link="base_link"/><child link="axle"/><axis xyz="0 1 0"/></joint>
</robot>
''')
    return vehicle


if __name__ == "__main__":
    print(json.dumps(build(*read_solidworks()), indent=1))
