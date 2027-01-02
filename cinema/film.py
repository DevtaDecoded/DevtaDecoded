"""RAMPRASAD, second cut: every frame is a full 3D render with a moving camera (artistic reconstruction).
  python film.py <shot> <outdir> [--frames a:b]            final frames, 1080x1920
  python film.py <shot> <outdir> --preview 0.1,0.5,0.9     small stills for checking
"""
import json, math, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Matrix, Vector, noise
from bpy_extras.object_utils import world_to_camera_view

import animals, cast, env, mats, reel, rig, ridge, shots
from filmplan import FPS, SHOTS, frames_of
from human import Human, face_hair, sphere, strands, tube, turban

MUGHAL, RAJPUT = reel.MUGHAL, reel.RAJPUT
V = Vector
ss = lambda k: (lambda x: x * x * (3 - 2 * x))(min(1.0, max(0.0, k)))


# ================================================================ sky and ground
def sky(sun, zenith, mid, horizon, glow, strength=1.0):
    """Painted sky: three-colour gradient with a soft halo round the sun."""
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, mats.lin(horizon)
    els[1].position, els[1].color = 0.16, mats.lin(mid)
    e = els.new(0.55)
    e.color = mats.lin(zenith)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    noisen = nt.nodes.new("ShaderNodeTexNoise")        # long streaked clouds
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.4, 1.4, 9.0)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noisen.inputs["Vector"])
    noisen.inputs["Scale"].default_value = 2.2
    noisen.inputs["Detail"].default_value = 8
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.5, 0.72
    nt.links.new(noisen.outputs["Fac"], mr.inputs["Value"])
    cl = nt.nodes.new("ShaderNodeMix")
    cl.data_type, cl.blend_type = "RGBA", "ADD"
    nt.links.new(mr.outputs["Result"], cl.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], cl.inputs["A"])
    cl.inputs["B"].default_value = tuple(c * 0.35 for c in mats.lin(glow)[:3]) + (1,)
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(tc.outputs["Generated"], dot.inputs[0])
    dot.inputs[1].default_value = V(sun).normalized()
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation, pw.use_clamp = "POWER", True
    nt.links.new(dot.outputs["Value"], pw.inputs[0])
    pw.inputs[1].default_value = 14.0
    halo = nt.nodes.new("ShaderNodeMix")
    halo.data_type, halo.blend_type = "RGBA", "ADD"
    nt.links.new(pw.outputs[0], halo.inputs["Factor"])
    nt.links.new(cl.outputs["Result"], halo.inputs["A"])
    halo.inputs["B"].default_value = tuple(c * 0.7 for c in mats.lin(glow)[:3]) + (1,)
    nt.links.new(halo.outputs["Result"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength


def ring(name, radius, base, amp, seed, mat, freq=5.0):
    """A mountain range all the way round, so the camera can look anywhere."""
    n = 900
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        p = V((math.cos(a) * radius, math.sin(a) * radius, 0))
        q = V((math.cos(a) * freq + seed, math.sin(a) * freq, seed * 0.31))
        top = base + amp * noise.fractal(q, 0.9, 2.1, 7) + amp * 0.06 * noise.noise(q * 14)
        verts += [p + V((0, 0, -40)), p + V((0, 0, max(0.5, top)))]
    for i in range(n):
        a, b = 2 * i, 2 * ((i + 1) % n)
        faces.append([a, b, b + 1, a + 1])
    ridge.mesh(name, verts, faces, mat)


def fort(angle, radius, z, mat):
    """Hill fort silhouette: curtain wall, round bastions and a palace block."""
    c = V((math.cos(angle) * radius, math.sin(angle) * radius, z))
    side = V((-math.sin(angle), math.cos(angle), 0))
    for k in range(-9, 10):
        p = c + side * k * 3.2 + V((0, 0, 1.6 * math.sin(k * 0.7)))
        tube("wall", [p + V((0, 0, -40)), p + V((0, 0, 2.6))], 1.9, mat, res=1)
        if k % 3 == 0:
            tube("bastion", [p + V((0, 0, -40)), p + V((0, 0, 4.6))], 2.9, mat, res=3)
        for m in (-1, 1):
            tube("merlon", [p + side * m * 0.8 + V((0, 0, 2.6)), p + side * m * 0.8 + V((0, 0, 3.4))], 0.45, mat, res=1)
    for k, h in ((-1, 9), (0, 13), (1, 8)):
        p = c + side * k * 4.6
        tube("palace", [p, p + V((0, 0, h))], 2.4, mat, res=2)
        sphere("dome", p + V((0, 0, h)), 2.5, mat, 20, 12, (1, 1, 0.9))


MOODS = {
    # sun azimuth from straight behind the subject (+Y), elevation, sun, energy, zenith, mid, horizon, halo, hills, mist, fill
    "dawn": (38, 0.20, "#ffab55", 5.5, "#16294f", "#8a6a86", "#f2a25c", "#ffc27a", ("#2a1c1a", "#4a3038", "#7a5060", "#a8738a"), "#d99a72", 140),
    "battle": (-48, 0.34, "#ffb866", 6.0, "#2d4468", "#b98a6c", "#e8b478", "#ffd596", ("#33231a", "#55392a", "#80604c", "#b0907a"), "#cfa070", 170),
    "dusk": (28, 0.11, "#ff6f2a", 5.5, "#0f1638", "#6a2f52", "#ee6a34", "#ff9a48", ("#150d14", "#2c1828", "#532a42", "#86465a"), "#a85646", 130),
    "night": (-40, 0.50, "#8aa8ff", 2.6, "#040817", "#0d1a38", "#233358", "#6f8ed0", ("#03060d", "#080e1c", "#0f1830", "#1a2748"), "#1b2a4c", 45),
}


def crag(seed, mat):
    """A weathered rock: rounded, ridged and layered, not a handful of flat facets."""
    import bmesh
    me = bpy.data.meshes.new("crag%d" % seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    off = V((seed * 7.3, seed * 2.1, seed * 4.7))
    for v in bm.verts:
        d = v.co.normalized()
        r = 1 + 0.42 * noise.fractal(d * 1.4 + off, 1.0, 2.0, 3) + 0.16 * noise.ridged_multi_fractal(d * 3.1 + off, 0.9, 2.1, 4, 1.0, 2.0) - 0.12
        r += 0.05 * math.sin(d.z * 17 + 3 * noise.noise(d * 2 + off))
        r += 0.085 * noise.fractal(d * 7.5 + off, 0.8, 2.1, 3) + 0.035 * noise.fractal(d * 19 + off, 0.8, 2.1, 2)
        v.co = V((d.x * r, d.y * r, d.z * r * (0.75 if d.z < 0 else 1.0)))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(52))
    return me


def valley(mood, seed=5):
    az, elev, sun_c, sun_e, zen, mid, hor, glow, hills, mist, fill = MOODS[mood]
    a = math.radians(az)
    sun = V((math.sin(a), math.cos(a), elev)).normalized()
    sky(sun, zen, mid, hor, glow, 1.0 if mood != "night" else 0.8)
    rig.sun(sun, sun_e, sun_c, 1.6)
    rig.sun(V((-0.7, -0.6, 0.55)), 0.9 if mood != "night" else 0.25, "#a8c0ff", 25)   # sky bounce on the front
    rig.area((-6, -8, 6), (0, 0, 2), fill * 2.2, 5.0, "#ffd9b0" if mood != "night" else "#8fa8e8")
    bpy.context.scene.view_settings.exposure = {"dawn": 0.75, "battle": 0.6, "dusk": 0.75, "night": 0.3}[mood]
    soil = mats.pbr_maps("soil", os.path.join(env.A, "dirt_diff_2k.jpg"), os.path.join(env.A, "dirt_nor_gl_2k.jpg"), os.path.join(env.A, "dirt_rough_2k.jpg"), 1.0,
                         (0.92, 0.66, 0.34))   # the turmeric-yellow earth the pass is named for
    rng = random.Random(seed)

    def gz(x, y):
        return noise.noise(V((x * 0.35, y * 0.35, 2))) * 0.14 * min(1, max(0, (abs(x) - 5) / 6))

    env._grid("ground", -60, 60, -60, 60, 160, 160, gz, soil, uv_scale=2.4)
    env._grid("floor", -1500, 1500, -1500, 1500, 20, 20, lambda x, y: -0.25, ridge.emit("floor", hills[2]))
    h = lambda i, z1: ridge.haze("h%d" % i, hills[i], hills[min(3, i + 1)], mist, -1, z1, (0.2, 0.08, 0.04, 0.02)[i])
    ring("r0", 120, 7.0, 6.0, seed, h(0, 6), 11.0)
    ring("r1", 260, 20.0, 16.0, seed + 6, h(1, 17), 7.0)
    ring("r2", 520, 44.0, 34.0, seed + 11, h(2, 40), 5.0)
    ring("r3", 980, 92.0, 66.0, seed + 17, h(3, 90), 4.0)
    fort(math.radians(100), 250, 27, h(1, 17))
    fort(math.radians(68), 505, 56, h(2, 40))
    # the walls of the pass: broken rock shoulders on both sides
    rock = mats.stone("#7a5234", 1.4)
    crags = [crag(s + 20, rock) for s in range(5)]
    for side in (-1, 1):
        for i in range(34):
            y = -55 + i * 3.4 + rng.uniform(-1.5, 1.5)
            x = side * (rng.uniform(21, 27) + 4 * noise.noise(V((y * 0.07, side, 0))))
            s = rng.uniform(2.6, 5.2)
            env._inst(crags[rng.randrange(5)], (x, y, s * 0.15), (s, s * rng.uniform(0.8, 1.5), s * rng.uniform(0.9, 1.9)), (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rng.random() * 6.3))
    # dry grass, pebbles, thorn trees
    grass = mats.simple("#a67c36", 0.8)
    tufts = []
    for k in range(4):
        blades = []
        for _ in range(46):
            bx, by = rng.gauss(0, 0.07), rng.gauss(0, 0.07)
            ln = rng.uniform(0.12, 0.40)
            lean = V((bx * 2.6, by * 2.6, 0))
            blades.append([V((bx, by, 0)), V((bx, by, ln * 0.65)) + lean * 0.4, V((bx, by, ln)) + lean])
        o = strands("tuft%d" % k, blades, 0.005, grass)
        tufts.append(o.data)
        bpy.data.objects.remove(o)
    for _ in range(800):
        x, y = rng.uniform(-30, 30), rng.uniform(-40, 45)
        if abs(x) < 3.2:
            continue
        k = rng.uniform(0.5, 1.6)
        env._inst(tufts[rng.randrange(4)], (x, y, gz(x, y)), (k, k, k), (0, 0, rng.random() * 6.3))
    peb = [env._rock_mesh(s, mats.stone("#6e4c34", 2.6)) for s in range(4)]
    for _ in range(900):
        x, y = rng.uniform(-28, 28), rng.uniform(-40, 45)
        s = rng.random() ** 4 * 0.45 + 0.025
        if abs(x) < 3.0 and s > 0.08:
            continue
        env._inst(peb[rng.randrange(4)], (x, y, gz(x, y) + s * 0.08), (s, s * rng.uniform(0.7, 1.4), s * 0.75), (0, 0, rng.random() * 6.3))
    leaf = mats.simple("#3f4a22", 0.9)
    wood = mats.simple("#3a2616", 0.9)
    crowns = [env._rock_mesh(s + 40, leaf) for s in range(3)]
    for _ in range(46):
        x, y = rng.choice((-1, 1)) * rng.uniform(13, 21), rng.uniform(-35, 50)
        h0 = rng.uniform(1.4, 2.8)
        tube("trunk", [(x, y, 0), (x + rng.uniform(-0.3, 0.3), y, h0)], 0.13, wood, [1.0, 0.6], res=1)
        for _ in range(5):
            s = rng.uniform(0.5, 1.0)
            env._inst(crowns[rng.randrange(3)], (x + rng.uniform(-1.1, 1.1), y + rng.uniform(-1.1, 1.1), h0 + rng.uniform(-0.1, 0.7)), (s, s, s * 0.45), (0, 0, rng.random() * 6.3))


def court():
    """The imperial hall, made large enough for an elephant."""
    env.court()
    for o in list(bpy.context.scene.collection.objects):
        if "moulding" in o.name or o.name.startswith(("side_arch", "post", "knob", "orb", "tassel", "stand", "bowl", "flame", "fire")):
            bpy.data.objects.remove(o)
        elif o.type in ("MESH", "CURVE"):
            o.scale = o.scale * 1.75
            o.location = o.location * 1.75
    bpy.context.scene.view_settings.exposure = 0.45
    rig.area((0, -6, 5), (0, -1, 1.5), 300, 4.0, "#ffe6c8")
    rig.area((-5, -6, 7), (0, -1, 2), 800, 2.5, "#ffd49c")
    rig.area((5, -3, 4), (0, -1, 2), 260, 3.0, "#b4c4ff")
    rig.area((2, 4, 6), (0, 0, 2.5), 500, 1.5, "#ffb060")     # rim light from behind
    stone = mats.stone("#8e3f2a", 1.6)
    gold = mats.metal("#c79a45", 0.33, 26.0)
    pillar = env._pillar_mesh(stone)
    for x in (-6.4, 6.4):
        for y in (-7.5, -2.5, 2.5, 7.0):
            env._inst(pillar, (x, y, 0), (1.5, 1.5, 1.6), (0, 0, 0))
            tube("lampstand", [(x * 0.86, y + 1.6, 0), (x * 0.86, y + 1.6, 1.5)], 0.05, gold)
            sphere("bowl", (x * 0.86, y + 1.6, 1.55), 0.22, gold, 24, 12, (1, 1, 0.45))
            sphere("flame", (x * 0.86, y + 1.6, 1.74), 0.07, mats.emissive("#ff8a22", 16.0), 10, 8, (1, 1, 2.2))


def stable():
    """A quiet stone enclosure with a single high window."""
    rig.world("#05060a", strength=1.0)
    stone = mats.stone("#6a4a38", 1.2)
    env._grid("floor", -7, 7, -9, 7, 90, 90, lambda x, y: noise.noise(V((x, y, 0))) * 0.02, mats.stone("#5a4632", 2.4))
    rng = random.Random(8)
    blocks = [env._rock_mesh(s + 60, stone) for s in range(2)]

    def wall(x0, y0, x1, y1, hole=None):
        n = int(math.hypot(x1 - x0, y1 - y0) / 1.05)
        ang = math.atan2(y1 - y0, x1 - x0)
        for row in range(11):
            for i in range(n + 1):
                k = (i + 0.5 * (row % 2)) / n
                p = (x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, 0.3 + row * 0.58)
                if hole and abs(p[0] - hole[0]) < hole[2] and abs(p[2] - hole[1]) < hole[3]:
                    continue
                env._box((0, 0, 0), (1.02, 0.5, 0.55), stone, 0.06)
                o = bpy.context.scene.collection.objects[-1]
                o.location = (p[0] + rng.uniform(-0.02, 0.02), p[1] + rng.uniform(-0.03, 0.03), p[2])
                o.rotation_euler = (0, 0, ang)

    wall(-6, 4.2, 6, 4.2, hole=(-2.6, 4.3, 1.0, 1.1))
    wall(-6, -8, -6, 4.2)
    wall(6, -8, 6, 4.2)
    env._box((-2.6, 4.75, 4.3), (2.1, 0.05, 2.3), mats.emissive("#b8c8ff", 3.0), 0.0)
    for k in range(-2, 3):
        tube("bar", [(-2.6 + k * 0.4, 4.2, 3.2), (-2.6 + k * 0.4, 4.2, 5.4)], 0.04, mats.metal("#3a342c", 0.5, 30), res=2)
    rig.area((-3.4, 2.8, 5.4), (0.2, -1.2, 2.2), 900, 0.6, "#aebcff")      # moonlight through the window
    rig.area((3.8, -4.5, 2.6), (0, -1, 2), 75, 2.0, "#ff9a4a")            # one lamp
    rig.area((0, -7, 3), (0, -1, 2), 60, 4.0, "#5566a0")
    straw = []
    for _ in range(2600):
        x, y = rng.uniform(-5.5, 5.5), rng.uniform(-7, 3.8)
        a = rng.random() * 6.3
        straw.append([V((x, y, 0.02)), V((x + math.cos(a) * 0.14, y + math.sin(a) * 0.14, 0.05)), V((x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, 0.02))])
    strands("straw", straw, 0.006, mats.simple("#8a6a2c", 0.9))


# ================================================================ actors
def pose(a, action, frame, pos=(0, 0, 0), face=0.0, bends=()):
    """Put an elephant at a moment of one of its clips, then add head, trunk or eyelid movement on top."""
    for b in ALL_BENT:
        if b in a.rig.pose.bones:
            a.rig.pose.bones[b].matrix_basis.identity()
    reel.ele_pose(a, action, frame, pos, face)
    # Rendering re-evaluates the clip and would wipe anything added on top of it, so let go of the clip:
    # the bones keep the pose they are in, and the bends below survive into the picture.
    a.rig.animation_data.action = None
    for bone, axis, deg in bends:
        pb = a.rig.pose.bones[bone]
        pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, axis)
    bpy.context.view_layer.update()


TRUNK = ["DEF-trunk_%02d" % i for i in range(1, 17)]
NECK = ["DEF-neck_01", "DEF-neck_02", "DEF-head"]
ALL_BENT = TRUNK + NECK + ["DEF-lid_upper.L", "DEF-lid_upper.R", "DEF-lid_lower.L", "DEF-lid_lower.R", "DEF-jaw"]


def nod(deg):
    return [(b, "X", deg * w) for b, w in zip(NECK, (0.25, 0.35, 0.4))]


def turn_head(deg):
    return [(b, "Z", deg * w) for b, w in zip(NECK, (0.3, 0.35, 0.35))]


def trunk_curl(deg, first=2, last=16, axis="X"):
    n = last - first + 1
    return [(b, axis, deg / n) for b in TRUNK[first - 1:last]]


def lids(k):
    return [("DEF-lid_upper.L", "X", 28 * k), ("DEF-lid_upper.R", "X", 28 * k), ("DEF-lid_lower.L", "X", -8 * k), ("DEF-lid_lower.R", "X", -8 * k)]


def ramprasad(with_mahout=False):
    a = reel.elephant("#7c140f")
    a.mahout = reel.mahout(a) if with_mahout else None
    return a


def _remove(prefixes, since):
    for o in list(bpy.context.scene.collection.objects):
        if o not in since and o.name.startswith(prefixes):
            bpy.data.objects.remove(o)


def gajraj():
    """Mughal elephant one: darker, larger, green cloth and a steel face plate."""
    before = set(bpy.context.scene.collection.objects)
    a = reel.elephant("#123824")
    mine = set(bpy.context.scene.collection.objects)
    for m in a.body.data.materials:
        animals._tint(m, 0.8, 0.62, (0.92, 0.86, 0.8, 1))
    steel = mats.metal("#6f747a", 0.32, 90.0, 0.4)
    brass = mats.metal("#b08a40", 0.35, 40.0)
    animals._skinned_shell(a, "faceplate", lambda v, n: v.y < -1.7 and v.z > 2.05 and abs(v.x) < 0.42 and n.y < -0.2, 0.06, steel, 0.02, 1, brass, 0.03)
    co = [a.body.matrix_world @ v.co for v in a.body.data.vertices]
    for x, z in ((0, 2.98), (-0.2, 2.75), (0.2, 2.75), (0, 2.5)):
        c = [v for v in co if abs(v.x - x) < 0.08 and abs(v.z - z) < 0.08 and v.y < -1.6]
        if c:
            p = min(c, key=lambda v: v.y)
            animals.follow(tube("spike", [p + V((0, -0.07, 0)), p + V((0, -0.3, 0.05))], 0.045, steel, [1.0, 0.05]), a.rig, "DEF-head")
    for o in bpy.context.scene.collection.objects:
        if o not in mine and o.parent is None and any(m.type == "ARMATURE" for m in o.modifiers):
            o.parent = a.rig
            o.matrix_parent_inverse = a.rig.matrix_world.inverted()
    a.rig.scale = (1.07, 1.07, 1.07)
    return a


def ranmadar():
    """Mughal elephant two: warm brown-grey, indigo cloth, open seat without a canopy."""
    before = set(bpy.context.scene.collection.objects)
    a = reel.elephant("#17245a")
    for m in a.body.data.materials:
        animals._tint(m, 1.15, 1.18, (1.0, 0.88, 0.76, 1))
    _remove(("chhatri", "valance", "canopy_rim", "finial", "spike", "post", "knob"), before)
    a.rig.scale = (0.96, 0.96, 0.96)
    return a


def pratap(x=0.0, y=0.0, face=0.0, reach=None):
    h = cast.make("pratap")
    cast.stand(h, 0.22)
    if reach == "R":
        h.arm("R", (-0.22, -0.72, -0.32), (0.08, -0.92, 0.36), (0.1, -0.75, 0.62))
        h.curl("R", 6)
    h.rig.location = (x, y, 0)
    h.rig.rotation_euler = (0, 0, math.radians(face))
    bpy.context.view_layer.update()
    return h


def hussain():
    base = dict(cast.SPECS["mansingh"])
    base.update(name="husain", seed=211, height=1.8, skin="#b07f5c")
    h = Human(base)
    h.mk = mk = cast.Marks(h)
    gold = mats.metal("#b08a40", 0.4, 26.0)
    c = mats.cloth("#14231c", 0.8, 800.0, "#8a7a3a", "buti")
    cast.base_clothes(h, mk, c, gold, "#3a3530", "#1c120c")
    cast.armour(h, mk, mats.metal("#5c6166", 0.3, 210.0, 0.55), gold)
    cast.skirt(h, mk, c, mk.knee - 0.05, 0.11, trim=gold)
    cast.sash(h, mk, "#0f5a32", "#d5a43c")
    face_hair(h, "mughal", "#0e0b0a")
    turban(h, "#0f5a32", "#d5a43c", "stripe", "mughal")
    return h


class Army:
    """Soldiers as instances of a few posed originals, free to march, sway and be thrown aside."""

    def __init__(self, coat, col, seeds, spots, face, jitter=0.25):
        tpl = [reel.soldier(coat, col, s, i == 1) for i, s in enumerate(seeds)]
        rng = random.Random(seeds[0] + len(spots))
        self.m = []
        for x, y in spots:
            p = V((x + rng.uniform(-jitter, jitter), y + rng.uniform(-jitter, jitter), 0))
            f = face + rng.uniform(-14, 14)
            e = reel.place_instance(tpl[rng.randrange(len(tpl))], p, f, rng.uniform(0.95, 1.05))
            self.m.append((e, p, math.radians(f), rng.random() * 6.3))

    def march(self, t, v=V((0, 0, 0)), bob=0.05, push=None):
        for e, p, f, ph in self.m:
            q = p + v * t
            z = abs(math.sin(t * 5.5 + ph)) * bob
            rx, ry = 0.05 * math.sin(t * 5.5 + ph), 0.04 * math.sin(t * 2.8 + ph)
            if push:
                centre, reach = push
                k = ss((q.y - centre.y + reach) / (reach * 1.4)) if abs(q.x - centre.x) < 3.2 else 0.0
                sg = 1 if q.x >= centre.x else -1
                q = q + V((sg * 2.4 * k, -0.6 * k, 0))
                z += 0.9 * math.sin(math.pi * k) * (0.6 if abs(p.x - centre.x) < 1.6 else 0.2)
                rx -= 1.2 * k * (1 if abs(p.x - centre.x) < 2.0 else 0.3)
                ry += 0.6 * sg * k
            e.location = (q.x, q.y, z)
            e.rotation_euler = (rx, ry, f)


def grid(xs, ys):
    return [(x, y) for x in xs for y in ys]


def arrow():
    root = bpy.data.objects.new("arrow", None)
    bpy.context.scene.collection.objects.link(root)
    wood = mats.leather("#6a4620", 0.4)
    parts = [tube("shaft", [(-0.55, 0, 0), (0.45, 0, 0)], 0.016, wood),
             tube("head", [(0.45, 0, 0), (0.62, 0, 0)], 0.04, mats.metal("#b8bcc2", 0.25, 60), [1.0, 0.02])]
    for s in (-1, 1):
        parts.append(tube("fl", [(-0.55, 0, 0), (-0.38, 0, 0.07 * s)], 0.012, mats.emissive("#ff9a30", 2.0), [0.3, 1.0]))
        parts.append(tube("fl2", [(-0.55, 0, 0), (-0.38, 0.07 * s, 0)], 0.012, mats.emissive("#ff9a30", 2.0), [0.3, 1.0]))
    for p in parts:
        p.parent = root
    return root


def mewar_flags(spots):
    ridge.R, ridge.F = V((1, 0, 0)), V((0, 1, 0))
    return [ridge.Flag(V((x, y, 0))) for x, y in spots]


# ================================================================ shots
def K(az, dist, h, tgt, lens):
    return (az, dist, h, V(tgt), lens)


def build_shot(name):
    """Build the scene. Returns dict(update(t), keys=[start, end camera], anchor(t), fstop, dust(s), shake)."""
    dur = SHOTS[name][1] - SHOTS[name][0]
    S = {"anchor": lambda t: V((0, 0, 0)), "fstop": 2.8, "dust": None, "update": lambda t: None, "focus": None}

    def gallop_rider():
        before = set(bpy.data.objects)
        up = reel.rider_on_horse()
        new = [o for o in bpy.data.objects if o not in before]
        horse = next(o for o in new if o.type == "ARMATURE" and o.parent is None)
        bpy.context.view_layer.update()
        for o in new:
            # fitted tack is only deformed by the rig: parent it, or it stays behind when Chetak moves
            if o.parent is None and any(m.type == "ARMATURE" and m.object == horse for m in o.modifiers):
                o.parent = horse
                o.matrix_parent_inverse = horse.matrix_world.inverted()
        return up, horse

    if name == "a01":                       # Chetak rears
        valley("dawn")
        up, horse = gallop_rider()
        flags = mewar_flags(((-3.6, 4.0), (3.9, 6.0)))
        army = Army(RAJPUT, RAJPUT, (2, 3), grid((-5.5, -4.1, 4.1, 5.5), (5, 7.4, 9.8)), 0)

        def update(t):
            up(0)
            animals.set_action(horse, "Rear")
            animals.set_time(2 + 30 * ss(t / 1.7) - 6 * ss((t - 2.1) / 0.6))
            bpy.context.view_layer.update()
            for i, f in enumerate(flags):
                f.update(t + i)
            army.march(t, bob=0.02)
        S.update(update=update, keys=[K(52, 9.4, 0.55, (0, -0.2, 2.0), 45), K(28, 7.0, 0.9, (0, -0.2, 2.15), 52)],
                 dust=lambda s: [(V((0.3, 0.6, 0.05)), 1.0), (V((-0.4, 0.4, 0.05)), 0.8)])

    elif name == "a02":                     # from the riders to Ramprasad
        valley("dawn")
        e = ramprasad(True)
        flags = mewar_flags(((-4.2, 3.0), (4.4, 4.0)))
        army = Army(RAJPUT, RAJPUT, (2, 3), grid((-6.6, -5.0, -3.4, 3.4, 5.0, 6.6), (-1.0, 1.6, 4.2)), 0)

        def update(t):
            pose(e, "01_Idle", 20 + t * 26, bends=nod(-4 * ss(t / dur)))
            for i, f in enumerate(flags):
                f.update(t + i)
            army.march(t, bob=0.015)
        S.update(update=update, keys=[K(-52, 19.0, 4.6, (1.0, 0, 2.2), 40), K(-18, 12.5, 1.1, (0, -0.4, 2.5), 50)])

    elif name == "a03":                     # the name: push in on the face, he trumpets
        valley("dawn")
        e = ramprasad(True)

        def update(t):
            k = ss((t - 0.15) / 0.7) * (1 - ss((t - 2.2) / 0.8))
            pose(e, "01_Idle", 90 + t * 30, bends=nod(-14 * k) + trunk_curl(-75 * k, 2, 7) + trunk_curl(-85 * k, 8, 12))
        S.update(update=update, keys=[K(26, 11.5, 0.5, (0, -1.2, 2.5), 55), K(14, 7.2, 1.0, (0, -1.7, 2.9), 68)], fstop=2.0)

    elif name in ("b01", "b02", "mem", "n01"):   # Maharana Pratap and Ramprasad
        valley("dusk" if name == "mem" else "dawn", seed=9)
        e = ramprasad(False)
        h = pratap(-0.17, -4.42, 180, "R")   # clear of the tusk tips (y = -3.4)
        flags = mewar_flags(((-5.0, 3.5), (5.2, 5.0))) if name == "n01" else []

        def update(t):
            k = ss(t / 1.6)
            # the trunk tip comes up to meet his hand, the head dips towards him
            pose(e, "01_Idle", 40 + t * 16, bends=nod(4 * k) + trunk_curl(-32 * k, 2, 7) + trunk_curl(-85 * k, 8, 12) + lids(0.35 * ss((t - 1.2) / 0.8)))
            for i, f in enumerate(flags):
                f.update(t + i)
        if name == "b01":
            keys = [K(-68, 14.5, 1.8, (0.0, -2.7, 2.0), 50), K(-56, 11.5, 1.5, (0.0, -3.2, 1.85), 55)]
        elif name == "b02":
            keys = [K(84, 8.6, 1.5, (0, -3.4, 1.8), 65), K(72, 6.8, 1.7, (0, -3.6, 1.85), 72)]
        elif name == "mem":
            keys = [K(-82, 10.0, 1.4, (0, -3.4, 1.9), 58), K(-74, 9.0, 1.5, (0, -3.5, 1.95), 62)]
        else:
            keys = [K(-50, 11.0, 1.1, (0, -3.0, 1.9), 52), K(-30, 23.0, 5.5, (0, -1.0, 2.6), 40)]
        S.update(update=update, keys=keys, fstop=1.8 if name in ("b02", "mem") else 2.8)

    elif name == "c01":                     # two armies
        valley("battle")
        a = Army(RAJPUT, RAJPUT, (2, 3), grid([-4.5 + 1.3 * i for i in range(8)], (6, 8, 10)), 0)
        b = Army(MUGHAL, "#e2d6bb", (5, 6), grid([-4.5 + 1.3 * i for i in range(8)], (-10, -12, -14)), 180)
        e = ramprasad(True)
        flags = mewar_flags(((-6.0, 7.0), (6.0, 9.0)))

        def update(t):
            a.march(t, V((0, -1.4, 0)), 0.09)
            b.march(t, V((0, 1.4, 0)), 0.09)
            pose(e, "02_Walk", t * 45, (0, 5.2 - t * 1.0, 0))
            for i, f in enumerate(flags):
                f.update(t + i)
        S.update(update=update, keys=[K(48, 31.0, 17.0, (0, -1.0, 0.5), 38), K(30, 24.0, 8.0, (0, -0.5, 1.5), 42)],
                 dust=lambda s: [(V((x, 6.6 - s * 1.4, 0)), 0.9) for x in (-4, -1, 2, 5)] + [(V((x, -10 + s * 1.4 - 1, 0)), 0.9) for x in (-3, 0, 3)])

    elif name in ("c02", "c03", "f02"):     # the charge
        valley("battle")
        e = ramprasad(name != "f02")
        speed = 3.6
        y0 = 5.0
        path = lambda s: V((0, y0 - s * speed, 0))
        men = Army(MUGHAL, "#e2d6bb", (5, 6), grid((-2.6, -1.4, -0.2, 1.1, 2.4), (y0 - 6.6, y0 - 8.2, y0 - 9.8, y0 - 11.4)), 180)

        def update(t):
            p = path(t)
            toss = 14 * math.sin(max(0.0, t * 5.0)) * ss((t - 0.5) / 0.4)
            pose(e, "03_Run", t * 40, p, bends=nod(-toss * 0.6) + trunk_curl(45 + toss, 5, 16))
            men.march(t, bob=0.05, push=(p + V((0, -2.6, 0)), 1.8))
        keys = {"c02": [K(58, 14.0, 3.6, (0, -1.8, 1.9), 44), K(40, 11.5, 2.6, (0, -1.8, 2.2), 48)],
                "c03": [K(72, 19.0, 5.2, (0, -2.5, 1.4), 42), K(50, 16.0, 3.4, (0, -2.0, 1.7), 45)],
                "f02": [K(-48, 19.0, 6.5, (0, -2.0, 1.6), 44), K(-30, 14.0, 3.4, (0, -1.5, 2.2), 48)]}[name]
        S.update(update=update, keys=keys, anchor=path, shake=0.05,
                 dust=lambda s: [(path(s) + V((dx, dy, 0)), 1.5) for dx, dy in ((-0.9, -0.9), (0.9, -0.5), (-0.6, 1.1), (0.7, 1.3))])

    elif name == "d01":                     # the Maharana rides
        valley("battle", seed=7)
        up, horse = gallop_rider()
        speed = 6.0
        path = lambda s: V((0, 7.0 - s * speed, 0))
        men = Army(MUGHAL, "#e2d6bb", (5, 6), grid((-7.5, -6.0, -4.5), (-11, -8, -5, -2, 1, 4)), 0)
        own = Army(RAJPUT, RAJPUT, (2, 3), grid((-3.4,), (2, 6, 9)), 0)

        def update(t):
            p = path(t)
            horse.location = p
            up(t)
            men.march(t, bob=0.03)
            own.march(t, V((0, -2.8, 0)), 0.12)
        S.update(update=update, keys=[K(72, 9.0, 1.0, (0, -0.4, 1.9), 50), K(46, 8.0, 1.2, (0, -0.6, 2.0), 52)], anchor=path, shake=0.04,
                 dust=lambda s: [(path(s) + V((0.2, 0.9, 0)), 1.1), (path(s) + V((-0.25, -0.5, 0)), 0.8)])

    elif name == "d02":                     # the lane he rides through, Man Singh ahead
        valley("battle", seed=7)
        up, horse = gallop_rider()
        path = lambda s: V((0, 9.0 - s * 6.0, 0))
        Army(MUGHAL, "#e2d6bb", (5, 6), grid((-8.0, -6.4, -4.8, -3.4, 3.4, 4.8, 6.4, 8.0), (-14, -11, -8, -5, -2, 1, 4)), 0).march(0.0)
        far = reel.elephant("#14402c")
        k = cast.make("mansingh")
        cast.stand(k, 0.2)
        k.rig.location = (0, -21.1, far.howdah_floor - 0.1)
        k.rig.rotation_euler = (0, 0, math.pi)
        bpy.context.view_layer.update()
        pose(far, "01_Idle", 30, (0, -21.0, 0), 180)

        def update(t):
            horse.location = path(t)
            up(t)
        S.update(update=update, keys=[K(178, 13.0, 4.5, (0, -4.0, 1.5), 42), K(170, 17.0, 10.0, (0, -6.0, 1.0), 38)], anchor=path, fstop=5.6,
                 dust=lambda s: [(path(s) + V((0.2, 0.9, 0)), 1.1)])

    elif name in ("e01", "e02"):            # the arrow, and the mahout falls
        valley("battle")
        e = ramprasad(True)
        h = e.mahout
        base = h.rig.matrix_basis.copy()
        hip = (h.world("upperleg01.L") + h.world("upperleg01.R")) / 2
        Army(MUGHAL, "#e2d6bb", (5, 6), grid((-8, -6, 6, 8), (-2, 1.5, 5)), 0).march(0.0)
        ar = arrow()
        t_hit = 1.85
        offset = 0.0 if name == "e01" else SHOTS["e02"][0] - SHOTS["e01"][0]

        def update(t):
            tt = t + offset
            react = ss((tt - 2.9) / 0.6)
            pose(e, "02_Walk", 20 + tt * 16, bends=nod(-14 * react) + turn_head(18 * react) + trunk_curl(90 * react, 5, 16))
            slump = ss((tt - t_hit) / 0.22)
            k = min(1.0, max(0.0, (tt - t_hit - 0.35) / 1.15))
            off = V((2.7 * (1 - (1 - k) ** 2), 0.15 * k, 0.45 * math.sin(math.pi * min(1.0, k * 1.6)) - 3.6 * k * k))
            h.rig.matrix_basis = base @ Matrix.Identity(4)
            bpy.context.view_layer.update()
            mw = h.rig.matrix_world.copy()
            local = Matrix.Translation(hip + off) @ Matrix.Rotation(0.22 * slump + 1.9 * k, 4, "Y") @ Matrix.Translation(-hip)
            h.rig.matrix_basis = local @ base
            bpy.context.view_layer.update()
            chest = h.world("spine02")
            d = V((-1.0, 0.25, -0.42)).normalized()          # from high on the far side
            flight = min(1.0, (tt - (t_hit - 0.75)) / 0.75)
            if tt < t_hit:
                d = V((0.9, 0.18, -0.38)).normalized()
                tip = chest - d * (1 - max(0.0, flight)) * 11.0 - d * 0.35
            else:
                d = (h.rig.matrix_world.to_3x3() @ V((1.0, 0.2, -0.4))).normalized()
                tip = chest - d * 0.2
            ar.location = tip
            ar.rotation_euler = d.to_track_quat("X", "Z").to_euler()
            for c in ar.children:
                c.hide_render = flight <= 0
        if name == "e01":
            keys = [K(32, 11.0, 2.4, (0, -1.0, 3.2), 55), K(24, 7.8, 3.0, (0, -1.2, 3.5), 62)]
        else:
            keys = [K(20, 10.0, 2.2, (0.8, -1.0, 2.6), 48), K(8, 11.0, 1.2, (0.2, -1.2, 2.6), 50)]
        S.update(update=update, keys=keys, fstop=2.2, dust=(lambda s: [(V((2.8, -1.2, 0)), 1.6)] if s > 0.7 else []) if name == "e02" else None)

    elif name == "f01":                     # alone: the eye
        valley("battle")
        e = ramprasad(False)

        def update(t):
            pose(e, "01_Idle", 30 + t * 24, bends=nod(11) + lids(0.18))
        S.update(update=update, keys=[K(48, 7.0, 2.3, (0.25, -1.9, 2.6), 78), K(38, 5.6, 2.5, (0.28, -2.0, 2.65), 88)], fstop=1.4)

    elif name in ("g01", "g02"):            # Gajraj and Ranmadar
        valley("battle" if name == "g01" else "dusk")
        g, r = gajraj(), ranmadar()
        for a in (g, r):
            a.m = reel.mahout(a)
        e = ramprasad(False)
        Army(MUGHAL, "#e2d6bb", (5, 6), grid((-9, -7, 7, 9), (2, 5, 8)), 0).march(0.0)
        path = lambda s: V((0, -s * 0.7, 0))

        def update(t):
            p = path(t)
            if name == "g01":
                pose(g, "02_Walk", t * 30, V((-1.65, 0.6, 0)) + p, -8, nod(-8))
                pose(r, "02_Walk", t * 30 + 52, V((1.75, 3.2, 0)) + p, 8, trunk_curl(100, 5, 16))
                pose(e, "01_Idle", 40, (0, -40, 0), 180)
            else:
                pose(g, "02_Walk", t * 22, V((-3.3, 4.2, 0)) + p, -14, nod(-6))
                pose(r, "02_Walk", t * 22 + 52, V((3.3, 4.8, 0)) + p, 14)
                pose(e, "05_Attack", t * 26, (0, -4.0, 0), 180, nod(-6))
        if name == "g01":
            keys = [K(-6, 16.0, 0.35, (0, 1.2, 2.0), 40), K(10, 13.5, 0.9, (0, 0.8, 2.9), 44)]
        else:
            keys = [K(-66, 18.5, 5.6, (0, 0.4, 2.0), 42), K(-20, 16.0, 3.6, (0, 0.4, 2.4), 44)]
        S.update(update=update, keys=keys, fstop=4.0, shake=0.03,
                 dust=lambda s: [(V((x, 2.0 - s * 0.7, 0)), 1.2) for x in ((-2.9, -1.5, 1.5, 2.9) if name == "g01" else (-3.5, 3.5))])

    elif name == "h01":                     # Husain Khan leaps across
        valley("battle")
        e = ramprasad(False)
        r = ranmadar()
        rm = reel.mahout(r)
        pose(r, "01_Idle", 10, (3.1, 0.5, 0), 6)
        h = hussain()
        h.turn("upperleg01.L", (1, 0, 0), -55)
        h.turn("upperleg01.R", (1, 0, 0), -15)
        h.turn("lowerleg01.L", (1, 0, 0), 75)
        h.turn("lowerleg01.R", (1, 0, 0), 40)
        h.arm("R", (-0.7, -0.2, 0.55), (-0.2, -0.6, 0.6))
        h.arm("L", (0.7, -0.35, 0.3), (0.3, -0.8, 0.35))

        def update(t):
            pose(e, "01_Idle", t * 30, (-1.4, 0, 0), -6, nod(-8 * ss((t - 3.4) / 0.5)) + turn_head(-22 * ss((t - 1.0) / 1.0)) * 1 + trunk_curl(90 * ss((t - 3.4) / 0.6), 5, 16))
            pose(r, "01_Idle", 90 + t * 30, (3.0, 0.4, 0), 6)
            k = ss((t - 1.6) / 1.8)
            a0 = V((3.0, 0.2, r.howdah_floor * 0.96))
            a1 = V((-1.4, -0.75, e.howdah_floor + 0.12))
            h.rig.location = a0.lerp(a1, k) + V((0, 0, 2.1 * math.sin(math.pi * k)))
            h.rig.rotation_euler = (0.4 * math.sin(math.pi * k), -0.55 * math.sin(math.pi * k), math.radians(-75 * ss(t / 1.2)))
        S.update(update=update, keys=[K(-14, 20.0, 2.2, (0.8, 0.0, 3.0), 44), K(8, 16.5, 3.6, (0.2, -0.2, 3.4), 48)], fstop=3.5)

    elif name == "h02":                     # the chains
        valley("dusk")
        e = ramprasad(False)
        ch = reel.body_chains()
        a = Army(MUGHAL, "#e2d6bb", (5, 6), [(3.0, -1.8), (-3.0, -1.6), (3.3, 1.2), (-3.4, 1.4), (2.4, -3.4), (-2.5, -3.6)], 0)
        for i, (obj, p, f, ph) in enumerate(a.m):
            obj_face = math.atan2(-p.x, p.y)
            a.m[i] = (obj, p, obj_face, ph)
        Army(MUGHAL, "#e2d6bb", (5, 6), grid((-8, -6, -4.6, 4.6, 6, 8), (3, 6, 9)), 0).march(0.0)

        def update(t):
            fight = 1 - ss((t - 2.4) / 1.4)
            pose(e, "05_Attack", 30 + t * 30 * (0.4 + 0.6 * fight), bends=nod(22 * (1 - fight)) + lids(0.5 * (1 - fight)))
            for i, c in enumerate(ch):
                c.show(min(1.0, max(0.0, (t - 0.25 - i * 0.6) / 1.0)))
            a.march(t, bob=0.06)
        S.update(update=update, keys=[K(30, 17.0, 5.2, (0, -0.8, 1.6), 44), K(6, 12.0, 1.4, (0, -0.9, 2.3), 50)], fstop=3.5, shake=0.025)

    elif name in ("i01", "i02"):            # before Akbar
        court()
        k = cast.make("akbar")
        for s, sg in (("L", 1), ("R", -1)):
            k.turn("upperleg01." + s, (0, 1, 0), -3 * sg)
        k.arm("R", (-0.34, -0.05, -1), (0.45, -0.82, -0.12), (0.7, -0.6, -0.1))
        k.arm("L", (0.3, 0.0, -1), (0.12, -0.3, -1), (0.05, -0.25, -1))
        k.curl("R", 28)
        k.curl("L", 30)
        if name == "i01":
            e = ramprasad(False)
            me = reel.link_mesh()
            guards = Army(MUGHAL, "#e2d6bb", (5, 6), grid((-3.6, 3.6), (-2.5, 0.0, 2.5)), 0, 0.05)
            guards.march(0.0, bob=0.0)
            k.rig.location = (1.55, -8.6, 0.45)
            k.rig.rotation_euler = (0, 0, math.radians(172))
            env._box((1.55, -8.6, 0.22), (2.4, 2.0, 0.44), mats.marble("#c9b795"), 0.05)
            env._box((1.55, -8.6, 0.45), (2.1, 1.7, 0.02), mats.cloth("#7a1420", 0.8, 500.0, "#d5a43c", "buti"), 0.0)
            chains = [reel.Chain(me, [(0.55, -1.5, 1.0), (2.3, -2.4, 0.1)], 0.2), reel.Chain(me, [(-0.55, -1.5, 1.0), (-2.3, -2.4, 0.1)], 0.2)]
            links = [(o, o.location.copy()) for c in chains for o in c.links]
            rig.area((3.4, -11.0, 3.4), (1.55, -8.6, 1.7), 170, 1.0, "#ffd9ac")

            def update(t):
                y = 3.4 - 0.85 * min(t, 3.6)
                pose(e, "02_Walk", t * 22 if t < 3.6 else 79, (0, y, 0), bends=nod(10))
                for o, p in links:
                    o.location = p + V((0, y, 0))
            S.update(update=update, keys=[K(13, 11.6, 2.9, (0.4, -2.0, 2.1), 41), K(9, 10.2, 2.7, (0.2, -1.6, 2.3), 47)], fstop=2.8)
        else:
            rig.area((-1.6, -2.2, 2.4), (0, 0, 1.55), 60, 0.8, "#ffd9ac")

            def update(t):
                k.rig.location = (0, 0, 0)
            S.update(update=update, keys=[K(-14, 3.4, 1.5, (0, 0, 1.47), 65), K(-5, 2.35, 1.62, (0, 0, 1.56), 72)], fstop=1.6)

    elif name in ("j01", "j02", "k01", "l01"):   # the fruit, the refusal, alone, hunger
        court()
        if name == "l01":
            for o in list(bpy.context.scene.collection.objects):
                if o.type == "LIGHT":
                    o.data.energy *= 0.16
                    o.data.color = (0.35, 0.45, 0.9)
            rig.area((-4, -1, 6), (0, -1.5, 2.5), 420, 0.8, "#9fb4ff")
            bpy.context.scene.view_settings.exposure = 0.2
        e = ramprasad(False)
        me = reel.link_mesh()
        reel.Chain(me, [(0.6, -1.5, 1.0), (2.4, -1.9, 0.08)], 0.2)
        reel.Chain(me, [(-0.6, -1.5, 1.0), (-2.4, -1.9, 0.08)], 0.2)
        if name != "k01":
            reel.fruits(-3.55)

        def update(t):
            if name == "j01":
                b = nod(4) + trunk_curl(-18 * ss((t - 0.8) / 1.2), 6, 16)
            elif name == "j02":                # he draws the trunk back and turns his face away
                k = ss((t - 0.35) / 1.0)
                b = turn_head(-34 * k) + nod(-5 * k) + trunk_curl(115 * k, 6, 16) + trunk_curl(-22 * k, 3, 8, "Z") + lids(0.45 * ss((t - 1.3) / 0.6))
            elif name == "k01":
                k = ss((t - 1.0) / 3.0)
                b = nod(12 * k) + lids(0.3 * k)
            else:
                k = ss((t - 2.6) / 2.0)
                b = turn_head(-20) + nod(6 + 12 * k) + lids(0.2 + 0.5 * k) + trunk_curl(30 * math.sin(t * 0.8), 9, 16)
            pose(e, "01_Idle", 30 + t * 14, bends=b)
        keys = {"j01": [K(22, 4.6, 1.7, (0, -3.7, 0.35), 75), K(-8, 11.5, 2.2, (0, -2.4, 1.9), 48)],
                "j02": [K(30, 10.0, 1.8, (0, -2.0, 2.3), 55), K(24, 7.2, 2.2, (0.1, -2.1, 2.5), 66)],
                "k01": [K(-16, 17.0, 1.3, (0, -0.5, 2.6), 42), K(-6, 9.5, 2.0, (0, -1.6, 2.7), 56)],
                "l01": [K(44, 6.8, 2.2, (0.25, -1.9, 2.5), 80), K(20, 7.6, 1.6, (0.1, -2.3, 2.1), 68)]}[name]
        S.update(update=update, keys=keys, fstop=1.6 if name in ("j02", "l01") else 2.4)

    elif name in ("m01", "m02"):            # the last days
        stable()
        e = ramprasad(False)
        offset = 0.0 if name == "m01" else SHOTS["m02"][0] - SHOTS["m01"][0]

        def update(t):
            tt = t + offset
            k = ss(tt / 6.8)
            pose(e, "01_Idle", 60 + 55 * (1 - math.exp(-tt / 3.0)), (0, 0, -0.42 * k), 0, nod(6 + 22 * k) + lids(ss((tt - 3.6) / 2.6)) + trunk_curl(18 * k, 11, 16))
        keys = ([K(-30, 12.5, 2.6, (0, -0.8, 2.0), 45), K(-18, 9.5, 2.0, (0, -1.4, 2.1), 52)] if name == "m01"
                else [K(34, 7.6, 1.5, (0.2, -1.9, 2.0), 68), K(26, 6.0, 1.7, (0.25, -2.1, 2.05), 78)])
        S.update(update=update, keys=keys, fstop=1.8)
    else:
        raise SystemExit("unknown shot " + name)
    return S


# ================================================================ render
def camera_at(S, cam, name, t):
    dur = SHOTS[name][1] - SHOTS[name][0]
    u = min(1.0, max(0.0, t / dur))
    u = 0.6 * u + 0.4 * u * u * (3 - 2 * u)
    (a0, d0, h0, g0, l0), (a1, d1, h1, g1, l1) = S["keys"]
    anchor = S["anchor"](t)
    tgt = g0.lerp(g1, u) + anchor
    pos = reel.cam_at(a0 + (a1 - a0) * u, d0 + (d1 - d0) * u, h0 + (h1 - h0) * u, tgt)
    k = S.get("shake", 0.0)
    if k:
        pos = pos + V((noise.noise(V((t * 7, 1, 0))), noise.noise(V((t * 7, 5, 0))), noise.noise(V((t * 7, 9, 0))))) * k * 1.6
    cam.look(pos, tgt, focus=tgt, lens=l0 + (l1 - l0) * u)


def puffs(S, cam, t):
    """Where the dust kicked up over the last second and a half now appears on screen."""
    out = []
    if not S["dust"]:
        return out
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    n0 = int(math.floor((t - 1.5) * 10))
    for n in range(n0, int(math.floor(t * 10)) + 1):
        s = n / 10
        age = t - s
        for j, (p, size) in enumerate(S["dust"](s)):
            r = random.Random(n * 131 + j)
            q = p + V((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), 0.15 + age * r.uniform(0.35, 0.8)))
            c = world_to_camera_view(sc, sc.camera, q)
            if c.z < 1.0:
                continue
            px = (0.35 + 0.75 * age) * size * cam.data.lens / 36 * 1920 / c.z
            a = 0.30 * min(1.0, age / 0.15) * max(0.0, 1 - age / 1.5)
            if a > 0.01 and -0.4 < c.x < 1.4 and -0.3 < c.y < 1.3:
                out.append((round(c.x, 4), round(1 - c.y, 4), round(px, 1), round(a, 3), r.randrange(6)))
    return out


def build(name, res=1.0, samples=8):
    sc = rig.fresh(int(1080 * res), int(1920 * res), samples)
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.transparent_max_bounces = 6
    sc.cycles.adaptive_threshold = 0.12
    sc.render.use_persistent_data = True
    S = build_shot(name)
    cam = rig.Camera(50, S["fstop"])
    cam.data.dof.use_dof = True
    return S, cam


if __name__ == "__main__":
    name, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    start = time.time()
    dur = SHOTS[name][1] - SHOTS[name][0]
    if "--preview" in sys.argv:
        us = [float(x) for x in sys.argv[sys.argv.index("--preview") + 1].split(",")]
        S, cam = build(name, 0.25, 6)
        for i, u in enumerate(us):
            t = u * dur
            S["update"](t)
            camera_at(S, cam, name, t)
            rig.render(os.path.join(out, "%s_%d.png" % (name, i)))
    else:
        n = frames_of(name)
        a, b = 0, n
        if "--frames" in sys.argv:
            a, b = (int(x) for x in sys.argv[sys.argv.index("--frames") + 1].split(":"))
        S, cam = build(name)
        for i in range(a, min(b, n)):
            t = i / FPS
            S["update"](t)
            camera_at(S, cam, name, t)
            rig.render(os.path.join(out, "f_%04d.png" % i))
            json.dump({"dust": puffs(S, cam, t)}, open(os.path.join(out, "f_%04d.json" % i), "w"))
            print("FRAME", name, i + 1, n, round(time.time() - start), flush=True)
    print("SHOTDONE", name, round(time.time() - start), flush=True)
