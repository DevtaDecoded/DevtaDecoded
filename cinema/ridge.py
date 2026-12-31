"""Test shot: Pratap on Chetak on an Aravalli ridge at sunrise. Code-built artistic reconstruction.
  python ridge.py still <u> <w> <h> <samples> <out.png>
  python ridge.py frames <first> <step> <outdir>      (resumable, 1920x1080)
"""
import math, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector, noise
from bpy_extras.object_utils import world_to_camera_view

import animals, cast, env, mats, rig, shots
from human import strands, tube

FPS, SECONDS = 24, 6.0
N = int(FPS * SECONDS)
F = Vector((-0.8, 0.6, 0)).normalized()          # view direction
R = Vector((F.y, -F.x, 0))                       # screen right
SUN = (F + R * 0.2 + Vector((0, 0, 0.13))).normalized()
HDR = os.path.join(env.A, "grasslands_sunset.hdr")


def hdr_rotation():
    """Turn the sky so its brightest point sits where our sun is."""
    im = bpy.data.images.load(HDR, check_existing=True)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[..., :3].sum(2)
    j, i = np.unravel_index(int(lum.argmax()), lum.shape)
    az_hdr = -((i + 0.5) / w - 0.5) * 2 * math.pi      # Blender equirectangular convention
    return math.degrees(az_hdr - math.atan2(SUN.y, SUN.x))


def emit(name, color, strength=1.0, color2=None, scale=0.05):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Strength"].default_value = strength
    if color2:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 9
        n.inputs["Roughness"].default_value = 0.72
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        els[0].position, els[0].color = 0.44, mats.lin(color)
        els[1].position, els[1].color = 0.6, mats.lin(color2)
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], e.inputs["Color"])
    else:
        e.inputs["Color"].default_value = mats.lin(color)
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def haze(name, color, color2, mist, z0, z1, scale):
    """Mountain colour: vertical gullies plus valley mist rising from below."""
    m = emit(name, color, 1.0, color2, scale)
    nt = m.node_tree
    e = next(n for n in nt.nodes if n.type == "EMISSION")
    geo = next(n for n in nt.nodes if n.type == "NEW_GEOMETRY")
    nz = next(n for n in nt.nodes if n.type == "TEX_NOISE")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 0.28)
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    base = e.inputs["Color"].links[0].from_socket
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = z0
    mr.inputs["From Max"].default_value = z1
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(mr.outputs["Result"], mx.inputs["Factor"])
    nt.links.new(base, mx.inputs["A"])
    mx.inputs["B"].default_value = mats.lin(mist)
    nt.links.new(mx.outputs["Result"], e.inputs["Color"])
    return m


def dapple(horse):
    """Grey dapples and finer coat variation so the horse does not read as smooth plastic."""
    for m in horse.body.data.materials:
        if m.name.split(".")[0] != "Coat":
            continue
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        src = b.inputs["Base Color"].links[0].from_socket
        tc = nt.nodes.new("ShaderNodeTexCoord")
        col = src
        for scale, lo, hi in ((11.0, 0.55, 1.35), (140.0, 0.8, 1.15)):
            n = nt.nodes.new("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = 4
            nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
            r = nt.nodes.new("ShaderNodeValToRGB")
            els = r.color_ramp.elements
            els[0].position, els[0].color = 0.4, (lo, lo, lo, 1)
            els[1].position, els[1].color = 0.62, (hi, hi * 0.98, hi * 0.95, 1)
            nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
            mx.inputs["Factor"].default_value = 1.0
            nt.links.new(col, mx.inputs["A"])
            nt.links.new(r.outputs["Color"], mx.inputs["B"])
            col = mx.outputs["Result"]
        nt.links.new(col, b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.55


def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def mountains(dist, base, amp, seed, mat, trees=0, tree_mat=None, rng=None):
    """A ridge line facing the camera; flat haze colour gives aerial perspective."""
    n, half = 520, dist * 0.95
    verts, faces, tops = [], [], []
    for i in range(n + 1):
        l = -half + 2 * half * i / n
        k = l / dist
        top = base + amp * (noise.fractal(Vector((k * 2.6 + seed, seed * 0.37, 0)), 0.9, 2.1, 7)) + amp * 0.07 * noise.noise(Vector((k * 45, seed, 0)))
        p = F * dist + R * l
        verts += [p + Vector((0, 0, -60)), p + Vector((0, 0, top))]
        tops.append((p, top))
    for i in range(n):
        a = 2 * i
        faces.append([a, a + 2, a + 3, a + 1])
    mesh("mount%d" % seed, verts, faces, mat)
    if trees:
        crowns = []
        for s in range(4):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
            o = bpy.context.object
            for v in o.data.vertices:
                d = v.co.normalized()
                v.co = d * (1 + 0.55 * noise.noise(d * 2.3 + Vector((s, 0, 0))) + 0.35 * noise.noise(d * 6 + Vector((0, s, 0))))
            o.data.materials.append(tree_mat)
            crowns.append(o.data)
            bpy.data.objects.remove(o)
        for _ in range(trees):
            p, top = tops[rng.randrange(len(tops))]
            s = rng.uniform(0.3, 1.0) * dist / 130
            z = top - rng.random() ** 1.4 * amp * 1.8
            env._inst(crowns[rng.randrange(4)], (p.x - F.x * 2, p.y - F.y * 2, z), (s, s, s * rng.uniform(0.6, 1.0)), (0, 0, rng.random() * 6.3))


def ledge_z(x, y):
    s = x * F.x + y * F.y
    drop = min(1.0, max(0.0, (s - 1.5) / 3.5))
    bumps = noise.fractal(Vector((x * 0.55, y * 0.55, 1.3)), 0.8, 2.2, 6) * 0.3
    near = min(1.0, max(0.0, (math.hypot(x, y) - 0.9) / 1.6))
    return bumps * (0.15 + 0.85 * near) - drop * drop * 14 - 0.015


class Flag:
    W, H, NU, NV = 1.25, 0.95, 36, 22

    def __init__(self, base):
        self.base = base
        m, nt, b = mats._new("flag")
        col = mats.lin("#e4670d")
        b.inputs["Base Color"].default_value = col
        b.inputs["Roughness"].default_value = 0.7
        b.inputs["Emission Color"].default_value = col
        b.inputs["Emission Strength"].default_value = 0.28
        tube("pole", [base + Vector((0, 0, -0.3)), base + Vector((0, 0, 3.45))], 0.022, mats.leather("#3a2210"))
        tube("finial", [base + Vector((0, 0, 3.45)), base + Vector((0, 0, 3.62))], 0.03, mats.metal("#d8a640", 0.25, 60), [1.0, 0.05])
        faces = []
        for i in range(self.NU):
            for j in range(self.NV):
                a = i * (self.NV + 1) + j
                faces.append([a, a + self.NV + 1, a + self.NV + 2, a + 1])
        self.ob = mesh("flag", self.points(0), faces, m)
        for p in self.ob.data.polygons:
            p.use_smooth = True

    def points(self, t):
        out = []
        for i in range(self.NU + 1):
            u = i / self.NU
            for j in range(self.NV + 1):
                v = j / self.NV
                notch = 1 - 0.42 * max(0, 1 - abs(v - 0.5) * 2) if u > 0.55 else 1
                x = u * self.W * (1 - (1 - notch) * (u - 0.55) / 0.45)
                top, bot = 3.4 - 0.16 * u, 3.4 - self.H + 0.42 * u
                wave = math.sin(u * 8.5 - t * 7.5 + v * 1.7) * 0.16 * u + math.sin(u * 17 - t * 12 - v * 3) * 0.045 * u
                z = bot + (top - bot) * v + math.sin(u * 6 - t * 6) * 0.06 * u - 0.1 * u * u
                out.append(self.base + R * x + F * wave + Vector((0, 0, z)))
        return out

    def update(self, t):
        for v, p in zip(self.ob.data.vertices, self.points(t)):
            v.co = p
        self.ob.data.update()


def build(w, h, samples):
    sc = rig.fresh(w, h, samples, exposure=0.0)
    sc.cycles.max_bounces = 4
    sc.cycles.adaptive_threshold = 0.05
    rng = random.Random(11)
    rig.world(hdri=HDR, strength=0.75, rot=hdr_rotation())
    rig.sun(SUN, 11.0, "#ff9838", 2.0)

    soil = mats.pbr_maps("soil", os.path.join(env.A, "dirt_diff_2k.jpg"), os.path.join(env.A, "dirt_nor_gl_2k.jpg"), os.path.join(env.A, "dirt_rough_2k.jpg"), 1.0, (0.8, 0.62, 0.42))
    env._grid("ledge", -9, 9, -9, 9, 260, 260, ledge_z, soil, uv_scale=2.2)
    env._grid("valley", -1500, 1500, -1500, 1500, 60, 60, lambda x, y: -32 + noise.noise(Vector((x * 0.02, y * 0.02, 0))) * 3, emit("floor", "#4a3a2a", 1.0, "#6e5539", 0.035))

    mountains(95, -12.0, 7.0, 3, haze("m1", "#1d1a10", "#3b301c", "#7a5c44", -34, -17, 0.22), 9000, haze("t1", "#17150c", "#4a3a1c", "#7a5c44", -34, -17, 1.6), rng)
    mountains(210, -6.0, 14.0, 8, haze("m2", "#46352d", "#6a5040", "#b08a72", -26, 0, 0.09), 3800, haze("t2", "#42322a", "#5e4838", "#b08a72", -26, 0, 0.5), rng)
    mountains(430, 7.0, 30.0, 14, haze("m3", "#76595a", "#94736a", "#cfa68c", -20, 24, 0.04))
    mountains(880, 36.0, 65.0, 21, haze("m4", "#a8898a", "#bb9a90", "#e8c3a0", -10, 80, 0.02))

    # boulders, dry grass and scrub on the ledge
    rock = mats.stone("#6e4c34", 2.6)
    rocks = [env._rock_mesh(s, rock) for s in range(6)]
    for k in range(900):
        x, y = rng.uniform(-6, 7), rng.uniform(-7, 6)
        if math.hypot(x, y) < 1.25:
            continue
        s = rng.random() ** 4 * 0.5 + 0.02
        env._inst(rocks[k % 6], (x, y, ledge_z(x, y) + s * 0.1), (s, s * rng.uniform(0.7, 1.4), s * 0.8), (0, 0, rng.random() * 6.3))
    grass = mats.simple("#a57c38", 0.8)
    tufts = []
    for t in range(4):
        lst = []
        for _ in range(70):
            bx, by = rng.gauss(0, 0.06), rng.gauss(0, 0.06)
            ln = rng.uniform(0.1, 0.34)
            lean = Vector((bx * 2.6, by * 2.6, 0))
            lst.append([Vector((bx, by, 0)), Vector((bx, by, ln * 0.65)) + lean * 0.4, Vector((bx, by, ln)) + lean])
        o = strands("tuft%d" % t, lst, 0.0028, grass)
        tufts.append(o.data)
        bpy.data.objects.remove(o)
    for k in range(750):
        x, y = rng.uniform(-6, 7), rng.uniform(-7, 6)
        if math.hypot(x, y) < 0.8:
            continue
        s = rng.uniform(0.4, 1.25)
        env._inst(tufts[k % 4], (x, y, ledge_z(x, y)), (s, s, s), (0, 0, rng.random() * 6.3))

    flag = Flag(R * 0.85 + F * 0.55)

    horse = animals.horse()
    horse.rig.scale = (0.97, 0.97, 0.97)
    man = cast.make("pratap")
    for s, sg in (("L", 1), ("R", -1)):
        man.leg(s, (0.66 * sg, -0.62, -0.43), (0.0, 0.24, -1), (0.08 * sg, -1, -0.12))
    man.turn("spine04", (1, 0, 0), 5)
    man.turn("neck02", (1, 0, 0), -4)
    man.turn("neck02", (0, 0, 1), 14)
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
    hand = (horse.rig.matrix_world @ horse.rig.pose.bones["Spine"].matrix).inverted() @ shots._grip(man, "L")
    muzzle = horse.rig.data.bones["Head"].matrix_local.inverted() @ horse.muzzle_rest
    reins = [tube("rein%d" % i, [(0, 0, 0)] * 12, 0.008, mats.leather("#3a160d")) for i in range(2)]
    dapple(horse)
    animals.set_action(horse.rig, "Idle")

    rig.area(-F * 3.2 - R * 2.0 + Vector((0, 0, 2.6)), (0, 0, 1.7), 60, 2.0, "#8fb0ff")   # cool sky fill
    rig.area(F * 1.6 + R * 1.4 + Vector((0, 0, 2.8)), (0, 0, 1.8), 260, 0.5, "#ff8c28")  # sunrise rim
    cam = rig.Camera(50, 2.4)

    def update(u):
        t = u * SECONDS
        animals.set_time((t * FPS * 0.8 + 6) % 96.0)
        flag.update(t)
        bpy.context.view_layer.update()
        mz = horse.rig.matrix_world @ horse.rig.pose.bones["Head"].matrix @ muzzle
        hd = horse.rig.matrix_world @ horse.rig.pose.bones["Spine"].matrix @ hand
        for i, r in enumerate(reins):
            side = Vector((0.075 if i == 0 else -0.075, 0, 0))
            p0 = mz + side
            for k, p in enumerate(r.data.splines[0].points):
                s = k / 11
                q = p0.lerp(hd, s) + side * math.sin(math.pi * s) * 1.6 + Vector((0, 0, -0.14 * math.sin(math.pi * s)))
                p.co = (q.x, q.y, q.z, 1)
        e = rig.ease(u)
        head = man.world("head")
        pos = (-F * (8.6 - 2.6 * e)) - R * (1.1 - 0.9 * e) + Vector((0, 0, 1.45 + 0.4 * e))
        tgt = Vector((0, -0.25, 1.75)).lerp(Vector((0, -0.3, 2.1)), e) + R * 0.15
        cam.look(pos, tgt, focus=head, lens=48 + 10 * e)

    return update


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "still":
        u, w, h, s = float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
        t = time.time()
        upd = build(w, h, s)
        upd(u)
        built = time.time() - t
        rig.render(sys.argv[6])
        print("STILL build", round(built, 1), "render", round(time.time() - t - built, 1), flush=True)
    else:
        first, step, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        os.makedirs(out, exist_ok=True)
        upd = None
        for i in range(first, N, step):
            path = os.path.join(out, "f%04d.png" % i)
            if os.path.exists(path):
                continue
            t = time.time()
            if upd is None:
                upd = build(1920, 1080, 24)
            upd(i / (N - 1))
            sc = bpy.context.scene
            bpy.context.view_layer.update()
            p = world_to_camera_view(sc, sc.camera, sc.camera.location + SUN * 5000)
            open(path[:-4] + ".sun", "w").write("%f %f" % (p.x, p.y))
            rig.render(path + ".tmp.png")
            os.replace(path + ".tmp.png", path)
            print("FRAME", i, round(time.time() - t, 1), flush=True)
        print("DONE", flush=True)
