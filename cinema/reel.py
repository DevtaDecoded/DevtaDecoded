"""Vertical reel 'Ram Prasad' (artistic reconstruction). Renders one shot: a background plate and
transparent character frames, composited later by reelpost.py.
  python reel.py <shot> <outdir>                 full quality, 1080x1920
  python reel.py <shot> <outdir> --preview [u]   small single frame for checking
"""
import json, math, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Matrix, Vector, noise
from bpy_extras.object_utils import world_to_camera_view

import animals, cast, env, mats, rig, ridge, shots
from human import Human, face_hair, sphere, strands, tube, turban

# name: (start, end, character frames per second)
SHOTS = {
    "s01": (0.00, 2.70, 12), "s02": (2.70, 6.15, 10), "s03": (6.15, 9.25, 10), "s04": (9.25, 12.10, 8),
    "s05": (12.10, 15.05, 7), "s06": (15.05, 17.30, 4), "s07": (17.30, 21.65, 12), "s08": (21.65, 25.40, 12),
    "s09": (25.40, 29.40, 10), "s10": (29.40, 32.30, 10), "s11": (32.30, 35.40, 10), "s12": (35.40, 38.00, 8),
    "s13": (38.00, 42.85, 10), "s14": (42.85, 46.80, 10), "s15": (46.80, 50.95, 10), "s16": (50.95, 52.95, 2),
    "s17": (52.95, 55.85, 6), "s18": (55.85, 58.50, 8), "s19": (58.50, 64.60, 7), "s20": (64.60, 71.85, 7),
    "s21": (71.85, 78.35, 7), "s22": (78.35, 80.45, 7), "s23": (80.45, 84.93, 7),
}
MUGHAL, RAJPUT = "#1f4a34", "#c8590f"
TRACK = []   # a world point to follow, filled by a shot while it animates


# ---------------------------------------------------------------- settings
def valley(mood, cam_pos, cam_tgt, fg, seed=5):
    F = Vector((cam_tgt[0] - cam_pos[0], cam_tgt[1] - cam_pos[1], 0)).normalized()
    R = Vector((F.y, -F.x, 0))
    side, elev, sun_e, sun_c, sky, mist, layers = {
        "dawn": (0.45, 0.17, 7.5, "#ff9a3c", 0.6, "#b9896a", ("#33261a", "#54402f", "#7d6158", "#a98c8c")),
        "battle": (-0.55, 0.30, 6.5, "#ffa552", 0.65, "#b58457", ("#33231a", "#55392a", "#7c5a49", "#a88573")),
        "dusk": (0.35, 0.09, 6.0, "#ff6a26", 0.45, "#8d4f45", ("#201418", "#3a2329", "#5c3942", "#8a5a5e")),
        "night": (-0.6, 0.55, 3.2, "#7d9dff", 0.12, "#1c2746", ("#060a14", "#0c1222", "#151e36", "#232f4d")),
    }[mood]
    sun = (F + R * side + Vector((0, 0, elev))).normalized()
    ridge.F, ridge.R, ridge.SUN = F, R, sun
    rig.world(hdri=ridge.HDR, strength=sky, rot=ridge.hdr_rotation())
    rig.sun(sun, sun_e, sun_c, 2.0)
    rig.area(Vector(cam_pos) + Vector((0, 0, 2.5)) - R * 3, cam_tgt, 160 if mood != "night" else 60, 3.0, "#ffe2c4" if mood != "night" else "#9fb6ff")
    soil = mats.pbr_maps("soil", os.path.join(env.A, "dirt_diff_2k.jpg"), os.path.join(env.A, "dirt_nor_gl_2k.jpg"), os.path.join(env.A, "dirt_rough_2k.jpg"), 1.0, (0.85, 0.66, 0.45))
    rng = random.Random(seed)

    def gz(x, y):
        d = math.hypot(x, y)
        return noise.noise(Vector((x * 0.35, y * 0.35, 2))) * 0.14 * min(1, max(0, (d - 5) / 6))

    env._grid("ground", -70, 70, -70, 70, 200, 200, gz, soil, uv_scale=2.4)
    if fg:
        bpy.data.objects["ground"].hide_render = True   # the shadow catcher replaces it
        return
    grass = mats.simple("#a57c38", 0.8)
    tufts = []
    for t in range(4):
        blades = []
        for _ in range(60):
            bx, by = rng.gauss(0, 0.07), rng.gauss(0, 0.07)
            ln = rng.uniform(0.12, 0.42)
            lean = Vector((bx * 2.6, by * 2.6, 0))
            blades.append([Vector((bx, by, 0)), Vector((bx, by, ln * 0.65)) + lean * 0.4, Vector((bx, by, ln)) + lean])
        o = strands("tuft%d" % t, blades, 0.0045, grass)
        tufts.append(o.data)
        bpy.data.objects.remove(o)
    for _ in range(1400):
        a, d = rng.uniform(0, 6.3), rng.uniform(3.2, 55)
        x, y = d * math.cos(a), d * math.sin(a)
        if (Vector((x, y, 0)) - Vector((cam_pos[0], cam_pos[1], 0))).length < 3.0 or (abs(x) < 2.0 and -6 < y < 3):
            continue
        k = rng.uniform(0.5, 1.5)
        env._inst(tufts[rng.randrange(4)], (x, y, gz(x, y)), (k, k, k), (0, 0, rng.random() * 6.3))
    env._grid("floor", -1600, 1600, -1600, 1600, 40, 40, lambda x, y: -0.16, ridge.emit("floor", layers[1], 1.0, mist, 0.05))
    h = lambda i: ridge.haze("m%d" % i, layers[i], layers[min(3, i + 1)], mist, -1, (7, 18, 42, 95)[i], (0.2, 0.08, 0.04, 0.02)[i])
    ridge.mountains(100, 5.5, 5.0, seed, h(0), 2200, ridge.haze("t1", layers[0], layers[1], mist, -1, 6, 1.4), rng)
    ridge.mountains(220, 15.0, 12.0, seed + 6, h(1))
    ridge.mountains(430, 34.0, 28.0, seed + 11, h(2))
    ridge.mountains(880, 82.0, 60.0, seed + 17, h(3))
    rock = mats.stone("#6e4c34", 2.6)
    rocks = [env._rock_mesh(s, rock) for s in range(5)]
    for _ in range(1100):
        a, d = rng.uniform(0, 6.3), rng.uniform(8.0, 45)
        x, y = d * math.cos(a), d * math.sin(a)
        if (Vector((x, y, 0)) - Vector((cam_pos[0], cam_pos[1], 0))).length < 3.5:
            continue
        s = rng.random() ** 4 * 0.5 + 0.03
        env._inst(rocks[rng.randrange(5)], (x, y, gz(x, y) + s * 0.08), (s, s * rng.uniform(0.7, 1.4), s * 0.75), (0, 0, rng.random() * 6.3))


# ---------------------------------------------------------------- actors
def to_collection(name, build):
    """Build something once and return an unlinked collection that can be instanced many times."""
    before = set(bpy.context.scene.collection.objects)
    build()
    coll = bpy.data.collections.new(name)
    for o in [o for o in bpy.context.scene.collection.objects if o not in before]:
        coll.objects.link(o)
        bpy.context.scene.collection.objects.unlink(o)
    return coll


def place_instance(coll, pos, face_deg=0.0, scale=1.0):
    e = bpy.data.objects.new("inst", None)
    e.instance_type = "COLLECTION"
    e.instance_collection = coll
    e.location, e.scale = pos, (scale,) * 3
    e.rotation_euler = (0, 0, math.radians(face_deg))
    bpy.context.scene.collection.objects.link(e)
    return e


def simple_man(coat, cloth_col, seed=4):
    base = dict(cast.SPECS["mansingh"])
    base.update(name="man%d" % seed, seed=seed * 13, height=1.72, skin="#9a6b48")
    h = Human(base)
    h.mk = cast.Marks(h)
    gold = mats.metal("#b08a40", 0.4, 26.0)
    c = mats.cloth(coat, 0.8, 800.0, "#b99339", "buti")
    cast.base_clothes(h, h.mk, c, gold, "#d8cdb4", "#33190f")
    cast.skirt(h, h.mk, c, h.mk.knee - 0.05, 0.11, trim=gold)
    cast.sash(h, h.mk, cloth_col, "#e2d6bb")
    face_hair(h, "commander", "#17110d")
    turban(h, cloth_col, "#e2d6bb", "stripe", "commander", "#0f5a32")
    return h


def soldier(coat, cloth_col, seed, raise_arm):
    def build():
        h = simple_man(coat, cloth_col, seed)
        for s, sg in (("L", 1), ("R", -1)):
            h.turn("upperleg01." + s, (0, 1, 0), -7 * sg)
        if raise_arm:
            h.arm("R", (-0.5, -0.35, 0.2), (-0.1, -0.6, 0.8), (0, -0.5, 0.9))
        else:
            h.arm("R", (-0.4, -0.15, -1), (-0.12, -0.75, -0.2), (-0.05, -1, 0))
        h.arm("L", (0.34, -0.1, -1), (0.05, -0.8, -0.35), (0, -1, -0.2))
        h.curl("R", 62)
        h.curl("L", 45)
        g = shots._grip(h, "R")
        sp = cast.spear(below=0.9, above=1.3)
        cast.place(sp, g, up=(0.02, -0.25 if raise_arm else -0.04, 1), face=(0, -1, 0))
        h.follow(sp, "wrist.R")
        sh = cast.dhal(0.25)
        e, w = h.world("lowerarm01.L"), h.world("wrist.L")
        cast.place(sh, e.lerp(w, 0.6) + Vector((0.06, -0.05, 0)), up=(0, -0.1, 1), face=(0.35, -1, 0.05))
        h.follow(sh, "lowerarm01.L")
    return to_collection("sold%d" % seed, build)


def elephant(color="#7c140f"):
    before = set(bpy.context.scene.collection.objects)
    a = animals.elephant(color)
    for o in bpy.context.scene.collection.objects:
        # fitted cloth is only deformed by the rig, so parent it too or it stays behind when the animal moves
        if o not in before and o.parent is None and any(m.type == "ARMATURE" for m in o.modifiers):
            o.parent = a.rig
            o.matrix_parent_inverse = a.rig.matrix_world.inverted()
    animals.shrink_ears(a)
    return a


def ele_pose(a, action, frame, pos=(0, 0, 0), face=0.0):
    ad = a.rig.animation_data
    if not ad or not ad.action or ad.action.name != action:
        animals.set_action(a.rig, action)
    lo, hi = bpy.data.actions[action].frame_range
    animals.set_time(lo + frame % (hi - lo))
    animals.shrink_ears(a)
    a.rig.location = pos
    a.rig.rotation_euler = (0, 0, math.radians(face))
    bpy.context.view_layer.update()


def mahout(a):
    h = simple_man("#7c1c12", RAJPUT, 7)
    for s, sg in (("L", 1), ("R", -1)):
        h.leg(s, (0.75 * sg, -0.8, -0.35), (0.1 * sg, 0.1, -1), (0.1 * sg, -1, -0.2))
    h.arm("R", (-0.36, -0.2, -1), (-0.05, -1, 0.0), (0, -1, -0.1))
    h.arm("L", (0.34, -0.2, -1), (0.0, -1, -0.1), (0, -1, -0.2))
    h.curl("R", 50)
    h.curl("L", 50)
    co = [a.body.matrix_world @ v.co for v in a.body.data.vertices]
    top = max(v.z for v in co if abs(v.y + 1.2) < 0.12 and abs(v.x) < 0.2)
    hip = (h.world("upperleg01.L") + h.world("upperleg01.R")) / 2
    h.rig.location = (0, -1.2 - hip.y, top + 0.1 - hip.z)
    bpy.context.view_layer.update()
    animals.follow(h.rig, a.rig, "DEF-neck_02")
    return h


def rider_on_horse(coat_value=None):
    horse = animals.horse()
    horse.rig.scale = (0.97, 0.97, 0.97)
    man = cast.make("pratap")
    for s, sg in (("L", 1), ("R", -1)):
        man.leg(s, (0.66 * sg, -0.62, -0.43), (0.0, 0.24, -1), (0.08 * sg, -1, -0.12))
    man.turn("spine04", (1, 0, 0), 9)
    man.turn("neck02", (1, 0, 0), -6)
    man.arm("L", (0.12, -0.3, -1), (-0.2, -1, -0.05), (-0.1, -1, -0.1))
    man.arm("R", (-0.38, -0.12, -1), (-0.1, -0.85, 0.12), (-0.05, -1, 0.05))
    man.curl("R", 62)
    man.curl("L", 50)
    shots._arm_pratap(man, False)
    hip = (man.world("upperleg01.L") + man.world("upperleg01.R")) / 2
    seat = horse.seat * 0.97
    man.rig.location = (0, seat.y - hip.y, seat.z + 0.075 - hip.z)
    bpy.context.view_layer.update()
    animals.follow(man.rig, horse.rig, "Spine")
    bpy.context.view_layer.update()
    ridge.dapple(horse)
    hand = (horse.rig.matrix_world @ horse.rig.pose.bones["Spine"].matrix).inverted() @ shots._grip(man, "L")
    muzzle = horse.rig.data.bones["Head"].matrix_local.inverted() @ horse.muzzle_rest
    reins = [tube("rein%d" % i, [(0, 0, 0)] * 12, 0.008, mats.leather("#3a160d")) for i in range(2)]
    animals.set_action(horse.rig, "Gallop")

    def update(t):
        animals.set_time((t * 22.0) % 12.0)
        bpy.context.view_layer.update()
        mz = horse.rig.matrix_world @ horse.rig.pose.bones["Head"].matrix @ muzzle
        hd = horse.rig.matrix_world @ horse.rig.pose.bones["Spine"].matrix @ hand
        for i, r in enumerate(reins):
            sd = Vector((0.075 if i == 0 else -0.075, 0, 0))
            for k, p in enumerate(r.data.splines[0].points):
                s = k / 11
                q = (mz + sd).lerp(hd, s) + sd * math.sin(math.pi * s) * 1.6 + Vector((0, 0, -0.14 * math.sin(math.pi * s)))
                p.co = (q.x, q.y, q.z, 1)
    return update


def link_mesh():
    bpy.ops.mesh.primitive_torus_add(major_radius=0.085, minor_radius=0.022, major_segments=24, minor_segments=8)
    o = bpy.context.object
    me = o.data
    me.materials.append(mats.metal("#6d665c", 0.38, 40.0))
    for v in me.vertices:
        v.co.x *= 1.35
    bpy.data.objects.remove(o)
    return me


class Chain:
    """Iron links along a path; `show` grows it from the first point."""

    def __init__(self, me, pts, sag=0.25):
        pts = [Vector(p) for p in pts]
        path = []
        for a, b in zip(pts, pts[1:]):
            n = max(2, int((b - a).length / 0.16))
            for i in range(n):
                s = i / n
                path.append(a.lerp(b, s) + Vector((0, 0, -sag * math.sin(math.pi * s))))
        self.links = []
        for i, p in enumerate(path[:-1]):
            d = (path[i + 1] - p).normalized()
            o = bpy.data.objects.new("link", me)
            bpy.context.scene.collection.objects.link(o)
            o.location = p
            o.rotation_euler = (d.to_track_quat("X", "Z").to_matrix() @ Matrix.Rotation(math.pi / 2 * (i % 2), 3, "X")).to_euler()
            self.links.append(o)

    def show(self, k):
        for i, o in enumerate(self.links):
            o.hide_render = i > k * len(self.links)


def body_chains(grow=True):
    me = link_mesh()
    return [Chain(me, [(2.6, -1.6, 0.05), (0.95, -0.9, 2.3), (0, -0.7, 2.95), (-0.95, -0.9, 2.3), (-2.4, -1.8, 0.05)]),
            Chain(me, [(-2.8, 0.9, 0.05), (-1.0, 0.5, 2.4), (0, 0.4, 3.0), (1.0, 0.5, 2.4), (2.7, 1.1, 0.05)]),
            Chain(me, [(1.9, -2.9, 0.05), (0.5, -1.75, 0.75), (-0.5, -1.75, 0.75), (-2.0, -2.9, 0.05)], 0.1)]


def fruits(y):
    rng = random.Random(3)
    gold = mats.metal("#c79a45", 0.3, 40.0)
    skins = [mats.simple("#e8a317", 0.45), mats.simple("#a4161a", 0.35), mats.simple("#6f8f1e", 0.5), mats.simple("#d96b0b", 0.5)]
    for k, x in enumerate((-1.15, 0.0, 1.15)):
        cy = y - (0.35 if k == 1 else 0.0)
        tube("plate", [(x, cy, 0.0), (x, cy, 0.05)], 0.52, gold)
        for i in range(70):
            a, d = rng.uniform(0, 6.3), rng.random() ** 0.5 * 0.4
            r = rng.uniform(0.07, 0.11)
            sphere("fruit", (x + d * math.cos(a), cy + d * math.sin(a), 0.1 + (0.42 - d) * rng.random() * 0.75), r, skins[(k + (i % 7 == 0) + (i % 11 == 0) * 2) % 4], 20, 12, (1, 1, rng.uniform(0.9, 1.3)))
        for i in range(9):
            a = rng.uniform(0, 6.3)
            p = Vector((x + 0.28 * math.cos(a), cy + 0.28 * math.sin(a), 0.22))
            q = Vector((math.cos(a + 1.4), math.sin(a + 1.4), 0)) * 0.17
            tube("banana", [p - q, p + Vector((0, 0, 0.09)), p + q], 0.04, mats.simple("#e6c229", 0.45), [0.3, 1.0, 0.3])
    for i in range(7):
        x = -1.9 + rng.uniform(-0.1, 0.25)
        tube("cane", [(x, y - 0.5 + i * 0.07, 0.05 + 0.03 * i), (x + 3.8, y - 0.9 + i * 0.09, 0.06 + 0.02 * i)], 0.028, mats.simple("#5d6b2a", 0.5))


def flag_at(base, t):
    ridge.R, ridge.F = Vector((1, 0, 0)), Vector((0, 1, 0))
    f = ridge.Flag(Vector(base))
    f.update(t)
    return f


# ---------------------------------------------------------------- shots
def cam_at(az, dist, height, tgt):
    a = math.radians(az)
    return Vector((tgt[0] + dist * math.sin(a), tgt[1] - dist * math.cos(a), height))


def L(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def setup(name, fg):
    """Return (camera spec, mood or 'court', actor builder). Camera spec = (az, dist, height, target, lens)."""
    S = {}

    def s01():
        up = rider_on_horse()
        return lambda t: up(t)

    def single(action, speed, pos=(0, 0, 0), color="#7c140f", with_mahout=False, y_from=None, face=0.0):
        a = elephant(color)
        if with_mahout:
            mahout(a)

        def update(t):
            p = pos
            if y_from is not None:
                p = (pos[0], y_from[0] + (y_from[1] - y_from[0]) * t / y_from[2], pos[2])
            ele_pose(a, action, t * speed, p, face)
        return update

    def s02():
        return single("02_Walk", 26, y_from=(1.6, -0.6, 3.45))

    def s03():
        return single("05_Attack", 30, with_mahout=True)

    def s04():
        a = elephant()
        b, c = elephant("#14402c"), elephant("#6a0d1c")
        flag_at((-3.4, 2.5, 0), 0.4)
        flag_at((3.6, 4.0, 0), 1.3)

        def update(t):
            ele_pose(a, "02_Walk", t * 22, (0, -0.4 - t * 0.35, 0))
            ele_pose(b, "02_Walk", t * 22 + 37, (-2.7, 3.6 - t * 0.35, 0), 6)
            ele_pose(c, "02_Walk", t * 22 + 71, (2.8, 4.6 - t * 0.35, 0), -6)
        return update

    def s05():
        a = elephant()
        h = cast.make("pratap")
        cast.stand(h, 0.22)
        h.arm("R", (-0.35, -0.5, -0.55), (0.25, -0.75, 0.25), (0.35, -0.6, 0.3))
        h.curl("R", 10)
        h.rig.location = (1.05, -2.45, 0)
        h.rig.rotation_euler = (0, 0, math.radians(-62))
        return lambda t: ele_pose(a, "01_Idle", 40 + t * 30)

    def army(coat, col, ys, xs, face, seeds):
        tpl = [soldier(coat, col, s, i == 1) for i, s in enumerate(seeds)]
        rng = random.Random(seeds[0])
        out = []
        for y in ys:
            for x in xs:
                out.append(place_instance(tpl[rng.randrange(len(tpl))], (x + rng.uniform(-0.25, 0.25), y + rng.uniform(-0.4, 0.4), 0), face + rng.uniform(-14, 14)))
        return out

    def s06():
        army(RAJPUT, RAJPUT, (-1.5, 0.3, 2.1, 3.9), [-3.6 + 0.9 * i for i in range(3)], 90, (2, 3))
        army(MUGHAL, "#e2d6bb", (-1.0, 0.8, 2.6, 4.4), [1.8 + 0.9 * i for i in range(3)], -90, (5, 6))
        flag_at((-2.6, 5.0, 0), 0.2)
        return lambda t: None

    def s07():
        a = elephant()
        mahout(a)
        men = army(MUGHAL, "#e2d6bb", (-5.2, -3.4, -1.6), (-2.5, -1.15, 1.2, 2.55), 0, (5, 6))
        base = [(m.location.copy(), m.rotation_euler.copy()) for m in men]

        def update(t):
            y = 4.5 - t * 2.1
            ele_pose(a, "03_Run", t * 32, (0, y, 0))
            front = y - 2.4
            for m, (p, r) in zip(men, base):
                k = min(1.0, max(0.0, (p.y - front + 1.4) / 2.2))  # pushed aside as the elephant reaches them
                sg = 1 if p.x > 0 else -1
                m.location = (p.x + sg * 2.0 * k, p.y - 0.5 * k, 0)
                m.rotation_euler = (r.x - 0.9 * k, r.y + 0.5 * sg * k, r.z)
        return update

    def s08():
        up = rider_on_horse()
        flag_at((-2.4, 2.0, 0), 0.9)
        army(RAJPUT, RAJPUT, (3.5, 5.5), (-4.0, -2.4, 2.4, 4.0), 0, (2, 3))
        return lambda t: up(t)

    def s09():
        a = elephant()
        h = mahout(a)
        base = h.rig.matrix_basis.copy()
        hip = (h.world("upperleg01.L") + h.world("upperleg01.R")) / 2

        def update(t):
            ele_pose(a, "02_Walk", t * 30, (0, 0, 0))
            slump = min(1.0, max(0.0, (t - 2.1) / 0.25))
            k = min(1.0, max(0.0, (t - 2.3) / 1.2))
            # thrown clear of the ear first, then gravity takes him (never through the elephant)
            off = Vector((2.7 * (1 - (1 - k) ** 2), 0.15 * k, 0.45 * math.sin(math.pi * min(1.0, k * 1.6)) - 3.6 * k * k))
            roll = Matrix.Rotation(0.18 * slump + 1.9 * k, 4, "Y")
            h.rig.matrix_basis = Matrix.Translation(hip + off) @ roll @ Matrix.Translation(-hip) @ base
            bpy.context.view_layer.update()
            TRACK.append(h.world("spine02"))
        return update

    def s10():
        return single("05_Attack", 38)

    def pair(t_speed=24, walk=True, z0=0.0):
        g, r = elephant("#1f4a34"), elephant("#15284f")
        mahout(g)

        def update(t):
            dy = -t * 0.55 if walk else 0.0
            ele_pose(g, "02_Walk", t * t_speed, (-1.75, 0.6 + dy, 0), -12)
            ele_pose(r, "02_Walk", t * t_speed + 55, (1.75, 1.0 + dy, 0), 12)
        return update

    def s11():
        army(MUGHAL, "#e2d6bb", (3.5, 5.0), (-4.5, -3.0, 0.0, 3.0, 4.5), 0, (5, 6))
        return pair()

    def s12():
        return pair(14, False)

    def s13():
        a, r = elephant(), elephant("#15284f")
        man = soldier(MUGHAL, "#e2d6bb", 9, True)
        e = place_instance(man, (3, 0, 3))

        def update(t):
            ele_pose(a, "01_Idle", t * 30, (-1.25, 0.2, 0), -8)
            ele_pose(r, "01_Idle", t * 30 + 90, (2.35, 0.6, 0), 10)
            k = min(1.0, max(0.0, (t - 1.2) / 2.2))
            k = k * k * (3 - 2 * k)
            e.location = L((2.35, 0.3, a.howdah_floor - 0.1), (-1.15, -0.5, a.howdah_floor - 0.15), k) + Vector((0, 0, 1.5 * math.sin(math.pi * k)))
            e.rotation_euler = (0.35 * math.sin(math.pi * k), -0.5 * math.sin(math.pi * k), math.radians(-70 * math.sin(math.pi * k)))
        return update

    def s14():
        a = elephant()
        ch = body_chains()
        army(MUGHAL, "#e2d6bb", (-1.4, 0.8), (-3.2, 3.2), 0, (5, 6))

        def update(t):
            ele_pose(a, "05_Attack", t * 20)
            for i, c in enumerate(ch):
                c.show(min(1.0, max(0.0, (t - 0.3 - i * 0.55) / 1.1)))
        return update

    def s15():
        a = elephant("#3a2a20")
        me = link_mesh()
        cs = [Chain(me, [(0.5, -1.5, 1.1), (2.2, -2.6, 0.25)], 0.2), Chain(me, [(-0.5, -1.5, 1.1), (-2.2, -2.6, 0.25)], 0.2)]
        army(MUGHAL, "#e2d6bb", (-2.6, -0.6, 1.4), (-2.3, 2.3), 0, (5, 6))

        def update(t):
            y = 1.8 - t * 0.5
            ele_pose(a, "02_Walk", t * 16, (0, y, 0))
        return update

    def s16():
        h = cast.make("akbar")
        for s, sg in (("L", 1), ("R", -1)):
            h.turn("upperleg01." + s, (0, 1, 0), -3 * sg)
        h.arm("R", (-0.34, -0.05, -1), (0.45, -0.82, -0.12), (0.7, -0.6, -0.1))
        h.arm("L", (0.3, 0.0, -1), (0.12, -0.3, -1), (0.05, -0.25, -1))
        h.curl("R", 28)
        h.curl("L", 30)
        h.turn("neck02", (0, 0, 1), 8)
        return lambda t: None

    def court_elephant(head_turn):
        a = elephant("#3a2a20")
        fruits(-3.15)
        me = link_mesh()
        Chain(me, [(0.6, -1.5, 1.0), (2.4, -1.9, 0.08)], 0.2)
        Chain(me, [(-0.6, -1.5, 1.0), (-2.4, -1.9, 0.08)], 0.2)

        def update(t):
            ele_pose(a, "01_Idle", 20 + t * 22)
            k = min(1.0, max(0.0, (t - 0.5) / 1.3)) * head_turn
            for bone, deg in (("DEF-neck_01", 14), ("DEF-neck_02", 16), ("DEF-head", 20)):
                pb = a.rig.pose.bones[bone]
                ad = a.rig.animation_data
                m = pb.matrix_basis.copy()
                pb.matrix_basis = m @ Matrix.Rotation(math.radians(deg * k), 4, "Z")
            bpy.context.view_layer.update()
        return update

    def s17():
        return court_elephant(0.0)

    def s18():
        return court_elephant(1.0)

    def s19():
        return single("01_Idle", 24)

    def s20():
        a = elephant("#3a2a20")
        me = link_mesh()
        for sg in (1, -1):
            Chain(me, [(0.55 * sg, -1.5, 0.9), (2.5 * sg, -2.2, 0.05)], 0.25)
        return lambda t: ele_pose(a, "01_Idle", 120 + t * 14)

    def s21():
        a = elephant("#3a2a20")

        def update(t):
            ele_pose(a, "01_Idle", 200 + t * 9)
            k = min(1.0, t / 5.0)
            k = k * k * (3 - 2 * k)
            for bone, deg in (("DEF-neck_01", 7), ("DEF-neck_02", 9), ("DEF-head", 12)):
                pb = a.rig.pose.bones[bone]
                pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg * k), 4, "X")
            a.rig.location = (0, 0, -0.35 * k)
            bpy.context.view_layer.update()
        return update

    def s22():
        return single("05_Attack", 26)

    def s23():
        a = elephant()
        f1, f2 = flag_at((-2.7, 0.8, 0), 0), flag_at((1.75, 1.4, 0), 2)

        def update(t):
            ele_pose(a, "01_Idle", 30 + t * 24)
            ridge.R, ridge.F = Vector((1, 0, 0)), Vector((0, 1, 0))
            f1.update(t)
            f2.update(t + 2)
        return update

    # mood, camera start, camera end: (azimuth, distance, height, target, lens)
    table = {
        "s01": ("dawn", (62, 9.5, 0.7, (0, -0.1, 1.85), 50), (48, 7.6, 0.9, (0, -0.4, 1.95), 55), s01),
        "s02": ("battle", (8, 13.5, 0.8, (0, 0, 2.2), 55), (3, 11.5, 0.9, (0, -0.3, 2.3), 55), s02),
        "s03": ("dawn", (26, 12.5, 0.6, (0, -0.4, 2.6), 52), (32, 10.5, 0.8, (0, -0.8, 2.8), 55), s03),
        "s04": ("dawn", (-16, 16.0, 2.6, (0, 1.2, 2.1), 50), (-8, 13.5, 2.2, (0, 0.6, 2.2), 52), s04),
        "s05": ("dawn", (34, 10.0, 1.5, (0.4, -1.7, 1.7), 60), (24, 8.2, 1.6, (0.45, -2.1, 1.7), 65), s05),
        "s06": ("battle", (0, 15.0, 4.6, (0, 1.4, 1.1), 52), (0, 12.0, 3.4, (0, 1.4, 1.3), 52), s06),
        "s07": ("battle", (16, 13.5, 0.75, (0, -1.0, 2.0), 45), (24, 12.0, 0.6, (0, -2.0, 2.2), 45), s07),
        "s08": ("battle", (26, 10.5, 1.0, (0, -0.2, 1.9), 55), (40, 8.5, 1.2, (0, -0.4, 2.0), 55), s08),
        "s09": ("battle", (38, 12.5, 2.2, (0, -0.6, 2.8), 55), (30, 9.5, 3.0, (0, -1.0, 3.2), 60), s09),
        "s10": ("battle", (-30, 13.0, 0.9, (0, -0.4, 2.3), 52), (-14, 11.0, 0.9, (0, -0.8, 2.5), 52), s10),
        "s11": ("battle", (0, 17.0, 1.4, (0, 0.6, 2.4), 48), (0, 14.0, 1.2, (0, 0.2, 2.5), 48), s11),
        "s12": ("dusk", (0, 14.5, 0.8, (0, 0.6, 2.4), 48), (0, 13.0, 0.9, (0, 0.6, 2.5), 48), s12),
        "s13": ("battle", (-6, 16.0, 2.4, (0.45, 0.3, 2.9), 50), (4, 13.5, 2.8, (0.2, 0.0, 3.2), 50), s13),
        "s14": ("battle", (24, 15.0, 2.6, (0, -0.4, 2.0), 50), (12, 12.5, 2.0, (0, -0.6, 2.2), 52), s14),
        "s15": ("court", (0, 12.0, 1.4, (0, 0.4, 2.1), 40), (6, 11.0, 1.5, (0, -0.2, 2.2), 42), s15),
        "s16": ("court", (-10, 3.3, 1.5, (0, 0, 1.47), 62), (-4, 2.4, 1.58, (0, 0, 1.55), 68), s16),
        "s17": ("court", (10, 11.5, 2.6, (0, -2.0, 1.3), 45), (4, 10.0, 2.4, (0, -2.2, 1.35), 46), s17),
        "s18": ("court", (26, 10.5, 1.6, (0, -1.8, 1.8), 48), (30, 9.0, 1.7, (0, -1.7, 2.0), 52), s18),
        "s19": ("dusk", (52, 9.0, 2.2, (0.25, -1.9, 2.4), 75), (44, 5.6, 2.35, (0.3, -2.05, 2.45), 85), s19),
        "s20": ("night", (28, 14.0, 1.0, (0, -0.4, 2.0), 50), (16, 11.5, 1.2, (0, -0.8, 2.1), 52), s20),
        "s21": ("dusk", (58, 13.5, 1.6, (0, -0.3, 1.9), 52), (50, 12.0, 1.4, (0, -0.6, 1.7), 55), s21),
        "s22": ("dawn", (70, 13.0, 0.6, (0, -0.4, 2.4), 52), (62, 11.5, 0.6, (0, -0.6, 2.6), 52), s22),
        "s23": ("dawn", (10, 13.0, 1.4, (0, 0, 2.7), 50), (2, 11.5, 1.5, (0, 0, 2.8), 50), s23),
    }
    return table[name]


def build(name, fg, res_scale=1.0, samples=None):
    mood, c0, c1, actors = setup(name, fg)
    sc = rig.fresh(int(1080 * res_scale), int(1920 * res_scale), samples or (12 if fg else 40))
    sc.cycles.max_bounces = 4
    sc.cycles.adaptive_threshold = 0.06 if fg else 0.03
    t0, t1, _ = SHOTS[name]
    dur = t1 - t0
    # the background plate and characters share one camera, taken from the middle of the move
    az, dist, h, tgt, lens = [(Vector(a).lerp(Vector(b), 0.5) if isinstance(a, tuple) else (a + b) / 2) for a, b in zip(c0, c1)]
    pos = cam_at(az, dist, h, tgt)
    if mood == "court":
        env.court()
        sc.view_settings.exposure = 0.55
        rig.area((0, -6, 5), (0, -1, 1.5), 260, 4.0, "#ffe6c8")
        if name != "s16":
            # room for an elephant: lift the arches away and keep the hall around it
            for o in list(bpy.context.scene.collection.objects):
                if o.name.startswith(("side_arch", "post", "knob", "orb", "tassel", "stand", "bowl", "flame", "fire")):
                    bpy.data.objects.remove(o)
                elif o.type in ("MESH", "CURVE"):
                    o.scale = o.scale * 1.75
                    o.location = o.location * 1.75
            rig.area((-4, -7, 7), (0, -1, 2), 700, 3.0, "#ffdcae")
            rig.area((5, -4, 4), (0, -1, 2), 250, 3.0, "#b9c8ff")
        setting = list(bpy.context.scene.collection.objects)
    else:
        valley(mood, pos, tgt, fg)
        setting = [o for o in bpy.context.scene.collection.objects]
    cam = rig.Camera(lens, 3.2)
    update = (lambda t: None)
    if fg:
        bpy.context.view_layer.update()
        for o in setting:
            if o.type in ("MESH", "CURVE"):
                o.visible_camera = False
                # floor slabs and carpets would shade the shadow catcher from above
                if mood == "court" and max((o.matrix_world @ Vector(c)).z for c in o.bound_box) < 0.2:
                    o.hide_render = True
        bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0.016))
        bpy.context.object.is_shadow_catcher = True
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = "RGBA"
        update = actors()
    cam.look(pos, tgt, focus=tgt, lens=lens)
    cam.data.dof.use_dof = not fg
    cam.data.dof.aperture_fstop = 2.0
    return update, dur


if __name__ == "__main__":
    name, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    preview = "--preview" in sys.argv
    t0, t1, fps = SHOTS[name]
    start = time.time()
    if preview:
        u = float(sys.argv[4]) if len(sys.argv) > 4 else 0.6
        update, dur = build(name, False, 0.3, 8)
        rig.render(os.path.join(out, "bg.png"))
        update, dur = build(name, True, 0.3, 6)
        update(u * dur)
        rig.render(os.path.join(out, "fg_000.png"))
        json.dump({"fps": fps, "frames": 1}, open(os.path.join(out, "meta.json"), "w"))
    else:
        update, dur = build(name, False)
        rig.render(os.path.join(out, "bg.png"))
        update, dur = build(name, True)
        n = max(1, int(math.ceil(dur * fps - 1e-6)))
        for i in range(n):
            update(i / fps)
            rig.render(os.path.join(out, "fg_%03d.png" % i))
            print("FRAME", name, i + 1, n, round(time.time() - start), flush=True)
        pts = []
        if TRACK:
            bpy.context.view_layer.update()
            sc = bpy.context.scene
            for p in TRACK:
                c = world_to_camera_view(sc, sc.camera, p)
                pts.append((c.x, 1 - c.y))
        json.dump({"fps": fps, "frames": n, "track": pts}, open(os.path.join(out, "meta.json"), "w"))
    print("SHOTDONE", name, round(time.time() - start), flush=True)
