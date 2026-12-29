"""Environments: Aravalli-style valley exterior and the imperial court interior."""
import math
import os
import random

import bpy
from mathutils import Matrix, Vector, noise

import mats
import rig
from human import _obj, sphere, strands, tube

A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "polyhaven")


def _grid(name, x0, x1, y0, y1, nx, ny, fz, mat, uv_scale=None):
    verts, faces = [], []
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            verts.append(Vector((x, y, fz(x, y))))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append([a, a + 1, a + nx + 2, a + nx + 1])
    o = _obj(name, verts, faces, mat)
    if uv_scale:
        uv = o.data.uv_layers.new(name="UVMap")
        for p in o.data.polygons:
            for li in p.loop_indices:
                v = o.data.vertices[o.data.loops[li].vertex_index].co
                uv.data[li].uv = (v.x / uv_scale, v.y / uv_scale)
    return o


def ground_z(x, y):
    d = math.hypot(x, y)
    flat = min(1.0, max(0.0, (abs(x) - 2.5) / 12.0))
    return noise.noise(Vector((x * 0.07, y * 0.07, 0))) * 0.9 * flat + noise.noise(Vector((x * 0.6, y * 0.6, 3))) * 0.05 * flat + max(0, d - 60) * 0.004


def _rock_mesh(seed, mat):
    verts, faces = [], []
    seg, rings = 24, 16
    for j in range(rings + 1):
        t = math.pi * j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            d = Vector((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)))
            r = 1 + 0.45 * noise.noise(d * 1.6 + Vector((seed, 0, 0))) + 0.22 * noise.noise(d * 4.5 + Vector((0, seed, 0)))
            v = d * r
            v.z = max(v.z, -0.35) * 0.68
            verts.append(v)
    for j in range(rings):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            faces.append([a, a + seg, b + seg, b])
    me = bpy.data.meshes.new("rock%d" % seed)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    return me


def _inst(me, loc, scale, rot):
    o = bpy.data.objects.new("i", me)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.scale = scale
    o.rotation_euler = rot
    return o


def _hill_mat():
    """Rock with scrub patches, fading into warm haze with distance (aerial perspective)."""
    m = bpy.data.materials.new("hill")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    out = nt.nodes["Material Output"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    def noise_node(scale, detail):
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        return n

    def ramp(src, stops):
        r = nt.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (p, c) in zip(els, stops):
            e.position, e.color = p, c
        nt.links.new(src, r.inputs["Fac"])
        return r.outputs["Color"]

    rock = ramp(noise_node(0.035, 9).outputs["Fac"], [(0.35, mats.lin("#4d3424")), (0.52, mats.lin("#8a623f")), (0.68, mats.lin("#b08a5e"))])
    scrub = ramp(noise_node(0.13, 8).outputs["Fac"], [(0.53, (0, 0, 0, 1)), (0.6, (1, 1, 1, 1))])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(scrub, mx.inputs["Factor"])
    nt.links.new(rock, mx.inputs["A"])
    mx.inputs["B"].default_value = mats.lin("#4a4a24")
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 2.5
    bump.inputs["Strength"].default_value = 0.8
    nt.links.new(noise_node(0.11, 10).outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    cam = nt.nodes.new("ShaderNodeCameraData")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 80
    mr.inputs["From Max"].default_value = 900
    mr.inputs["To Max"].default_value = 0.85
    nt.links.new(cam.outputs["View Distance"], mr.inputs["Value"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = mats.lin("#c9a684")
    em.inputs["Strength"].default_value = 0.85
    ms = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mr.outputs["Result"], ms.inputs["Fac"])
    nt.links.new(b.outputs["BSDF"], ms.inputs[1])
    nt.links.new(em.outputs["Emission"], ms.inputs[2])
    nt.links.new(ms.outputs["Shader"], out.inputs["Surface"])
    return m


def valley(sun_dir=(-0.55, -0.45, 0.42), seed=4, sun_energy=4.2):
    """Haldighati-inspired pass: turmeric soil, boulders, dry grass, thorn trees and layered ridges.
    Artistic reconstruction, not surveyed terrain."""
    rng = random.Random(seed)
    rig.world(hdri=os.path.join(A, "kloofendal_noon.hdr"), strength=0.55, rot=120)
    rig.sun(sun_dir, sun_energy, "#ffc98a", 1.2)
    soil = mats.pbr_maps("soil", os.path.join(A, "dirt_diff_2k.jpg"), os.path.join(A, "dirt_nor_gl_2k.jpg"), os.path.join(A, "dirt_rough_2k.jpg"), 1.0, (1.45, 0.98, 0.52))
    _grid("ground_near", -60, 60, -90, 60, 240, 300, ground_z, soil, uv_scale=2.6)
    _grid("ground_far", -900, 900, -1200, 700, 90, 95, lambda x, y: ground_z(x, y) - (0.6 if (-60 < x < 60 and -90 < y < 60) else 0.0), soil, uv_scale=2.6)

    hill = _hill_mat()

    def ridge(name, dist, height, width, offset):
        def fz(x, y):
            r = math.hypot(x, y)
            band = math.exp(-((r - dist) / width) ** 2)
            n = abs(noise.noise(Vector((x * 0.006 + offset, y * 0.006, 0))))
            n2 = noise.fractal(Vector((x * 0.022, y * 0.022, offset)), 1.0, 2.1, 5)
            return -3 + band * height * max(0.15, 0.55 + 1.1 * n + 0.3 * n2)
        ext = dist + width * 2
        _grid(name, -ext, ext, -ext, ext, 230, 230, fz, hill)

    ridge("ridge_near", 150, 34, 40, 2.0)
    ridge("ridge_mid", 330, 80, 70, 9.0)
    ridge("ridge_far", 700, 150, 120, 17.0)

    rock_mat = mats.stone("#8c6446", 2.2)
    rocks = [_rock_mesh(s, rock_mat) for s in range(6)]
    for k in range(520):
        x = rng.uniform(-75, 75)
        y = rng.uniform(-100, 70)
        if abs(x) < 3.4:
            continue
        s = rng.random() ** 3 * 1.5 + 0.06
        _inst(rocks[k % 6], (x, y, ground_z(x, y) + s * 0.12), (s, s * rng.uniform(0.7, 1.3), s), (0, 0, rng.random() * 6.28))
    for k in range(2600):  # pebbles
        x, y = rng.gauss(0, 9), rng.gauss(0, 14)
        s = rng.uniform(0.012, 0.055)
        _inst(rocks[k % 6], (x, y, ground_z(x, y)), (s, s, s), (rng.random(), rng.random(), rng.random() * 6))

    grass_mat = mats.simple("#b08a46", 0.8)
    tufts = []
    for t in range(4):
        lst = []
        for _ in range(90):
            bx, by = rng.gauss(0, 0.07), rng.gauss(0, 0.07)
            ln = rng.uniform(0.16, 0.46)
            lean = Vector((bx * 2.4 + rng.gauss(0, 0.05), by * 2.4 + rng.gauss(0, 0.05), 0))
            lst.append([Vector((bx, by, 0)), Vector((bx, by, ln * 0.65)) + lean * 0.4, Vector((bx, by, ln)) + lean])
        o = strands("tuft%d" % t, lst, 0.0035, grass_mat)
        tufts.append(o.data)
        bpy.data.objects.remove(o)
    for k in range(1100):
        x = rng.uniform(-40, 40)
        y = rng.uniform(-60, 40)
        if abs(x) < 2.2:
            continue
        s = rng.uniform(0.5, 1.4)
        _inst(tufts[k % 4], (x, y, ground_z(x, y)), (s, s, s), (0, 0, rng.random() * 6.28))

    # thorn trees: branching trunk with clouds of small leaves
    bark = mats.stone("#3c2a1c", 9)
    leaf = mats.simple("#56622a", 0.75)
    verts, faces = [], []
    for _ in range(2600):
        while True:
            p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if p.length < 1:
                break
        p = Vector((p.x * 2.2, p.y * 2.2, 3.4 + p.z * 0.62))
        u = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * 0.085
        v = u.orthogonal().normalized() * 0.038
        n = len(verts)
        verts += [p - u, p + v, p + u, p - v]
        faces.append([n, n + 1, n + 2, n + 3])
    leaves = bpy.data.meshes.new("leaves")
    leaves.from_pydata([tuple(v) for v in verts], [], faces)
    leaves.materials.append(leaf)
    limbs = []
    for j in range(7):
        a = j / 7 * 6.28
        pts = [(0, 0, 0), (0.08, 0.05, 1.3), (math.cos(a) * 0.6, math.sin(a) * 0.6, 2.4), (math.cos(a) * 1.7, math.sin(a) * 1.7, 3.3 + rng.uniform(-0.3, 0.3))]
        o = tube("limb", pts, 0.15, bark, [1.0, 0.85, 0.45, 0.12])
        limbs.append(o.data)
        bpy.data.objects.remove(o)
    for _ in range(46):
        x = rng.uniform(9, 95) * rng.choice((-1, 1))
        y = rng.uniform(-130, 80)
        s = rng.uniform(0.7, 1.35)
        loc = (x, y, ground_z(x, y))
        rz = rng.random() * 6.28
        _inst(leaves, loc, (s, s, s), (0, 0, rz))
        for limb in limbs:
            _inst(limb, loc, (s, s, s), (0, 0, rz))


def dust(center, size, density=0.35, seed=0.0):
    """A small noisy dust volume (used behind hooves)."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.scale = size
    o.location = center
    m = bpy.data.materials.new("dust")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    out = nt.nodes["Material Output"]
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = mats.lin("#d9b07c")
    vol.inputs["Anisotropy"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 5.0
    n.inputs["Detail"].default_value = 5
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (seed, 0, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], ln.inputs[0])

    def math_node(op, a, b):
        x = nt.nodes.new("ShaderNodeMath")
        x.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                nt.links.new(v, x.inputs[i])
        x.use_clamp = True
        return x.outputs[0]

    fall = math_node("SUBTRACT", 1.0, math_node("MULTIPLY", ln.outputs["Value"], 2.0))
    lump = math_node("MULTIPLY", math_node("SUBTRACT", n.outputs["Fac"], 0.46), 5.0)
    d = nt.nodes.new("ShaderNodeMath")
    d.operation = "MULTIPLY"
    d.inputs[1].default_value = density * 6
    nt.links.new(math_node("MULTIPLY", fall, lump), d.inputs[0])
    nt.links.new(d.outputs[0], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    o.data.materials.append(m)
    return o, mp


# ------------------------------------------------------------------ imperial court
def _arch_panel(name, w, h, aw, spring, rise, depth, mat):
    """Wall slab spanning a bay with a cusped (multifoil) arch opening."""
    N = 80
    verts, faces = [], []
    for i in range(N + 1):
        th = math.pi * (1 - i / N)
        cusp = abs(math.sin(th * 5.5)) * 0.07
        x = math.cos(th) * (aw / 2 - cusp)
        z = spring + math.sin(th) ** 0.85 * (rise - 0.1) + cusp * math.sin(th) + (0.12 * max(0, 1 - abs(x) / 0.25))
        verts += [Vector((x, -depth / 2, z)), Vector((x, -depth / 2, h)), Vector((x, depth / 2, z)), Vector((x, depth / 2, h))]
    for i in range(N):
        a, b = i * 4, (i + 1) * 4
        faces += [[a, b, b + 1, a + 1], [a + 2, a + 3, b + 3, b + 2], [a, a + 2, b + 2, b]]
    for s in (-1, 1):
        x0, x1 = sorted((s * aw / 2, s * w / 2))
        n = len(verts)
        verts += [Vector((x, y, z)) for x in (x0, x1) for y in (-depth / 2, depth / 2) for z in (spring, h)]
        faces += [[n, n + 4, n + 5, n + 1], [n + 2, n + 3, n + 7, n + 6], [n, n + 2, n + 6, n + 4]]
    o = _obj(name, verts, faces, mat, smooth=False)
    edge = [Vector((verts[i * 4].x, -depth / 2 - 0.012, verts[i * 4].z)) for i in range(N + 1)]
    t = tube(name + "_moulding", edge, 0.035, mats.metal("#c79a45", 0.35, 30.0))
    t.parent = o
    return o


def _pillar_mesh(mat):
    prof = [(0.0, 0), (0.46, 0), (0.46, 0.22), (0.36, 0.28), (0.4, 0.42), (0.27, 0.62), (0.22, 0.75), (0.215, 2.9), (0.19, 3.2), (0.26, 3.28), (0.2, 3.36), (0.3, 3.5), (0.45, 3.62), (0.48, 3.72), (0, 3.72)]
    seg = 96
    verts, faces = [], []
    for r, z in prof:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            flute = 1 + (0.07 * abs(math.sin(a * 8)) - 0.035 if 0.3 < z < 3.55 else 0)
            verts.append(Vector((r * flute * math.cos(a), r * flute * math.sin(a), z)))
    for j in range(len(prof) - 1):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            faces.append([a, b, b + seg, a + seg])
    me = bpy.data.meshes.new("pillar")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    return me


def _box(c, s, mat, bevel=0.01):
    from animals import _box as b
    return b("b", c, s, mat, bevel)


def court():
    """Akbar stands at the origin facing -Y; the throne dais is behind him."""
    rng = random.Random(9)
    rig.world("#0e0906", strength=1.0)
    stone = mats.stone("#8e3f2a", 1.6)
    pale = mats.stone("#b98a63", 2.0)
    gold = mats.metal("#c79a45", 0.33, 26.0)
    _box((0, 0, -0.1), (16, 22, 0.2), mats.marble("#bfae90"), 0.0)
    carpet = mats.cloth("#5c0f16", 0.95, 500.0, "#b9822d", "buti")
    _box((0, -1.0, 0.006), (3.0, 9.0, 0.012), carpet, 0.0)
    for s in (-1, 1):
        _box((s * 1.56, -1.0, 0.01), (0.14, 9.0, 0.015), mats.cloth("#c08f2e", 0.8), 0.0)
        _box((s * 1.36, -1.0, 0.012), (0.05, 9.0, 0.012), mats.cloth("#10264a", 0.8), 0.0)
    pillar = _pillar_mesh(stone)
    ys = [-2.4, 0.6, 3.6]
    for x in (-3.0, 3.0):
        for y in ys:
            _inst(pillar, (x, y, 0), (1, 1, 1), (0, 0, 0))
    for x in (-3.0, 3.0):
        for y in (-0.9, 2.1):
            a = _arch_panel("side_arch", 3.0, 5.4, 2.55, 3.55, 1.0, 0.34, pale)
            a.location = (x, y, 0)
            a.rotation_euler = (0, 0, math.pi / 2 if x < 0 else -math.pi / 2)
    # back wall: three arches, the central one holding the throne alcove
    for x, w in ((-3.6, 2.6), (0.0, 4.6), (3.6, 2.6)):
        a = _arch_panel("back_arch", w, 5.6, w - 0.6, 2.7 if w > 3 else 2.4, 1.55 if w > 3 else 1.0, 0.4, stone)
        a.location = (x, 3.7, 0)
    _box((0, 4.9, 2.8), (12, 0.2, 5.6), mats.cloth("#3a0b12", 0.9, 300.0, "#8a6222", "buti"), 0.0)
    # jali screens glowing with daylight in the side arches
    glow = mats.emissive("#ffd49a", 2.6)
    for x in (-3.6, 3.6):
        _box((x, 4.55, 1.9), (1.7, 0.04, 2.8), glow, 0.0)
        for k in range(-10, 11):
            for d in (-1, 1):
                t = tube("jali", [(x + k * 0.17 - d * 1.5, 4.45, 0.4), (x + k * 0.17 + d * 1.5, 4.45, 3.4)], 0.02, pale, res=1)
                cu = t.data.splines[0]
                pts = [Vector(p.co[:3]) for p in cu.points]
                lo, hi = x - 0.85, x + 0.85
                q0, q1 = pts
                dirv = q1 - q0
                ts = sorted(((lo - q0.x) / dirv.x, (hi - q0.x) / dirv.x))
                if ts[1] <= 0 or ts[0] >= 1:
                    bpy.data.objects.remove(t)
                    continue
                for p, tt in zip(cu.points, (max(0, ts[0]), min(1, ts[1]))):
                    p.co = (*(q0 + dirv * tt), 1)
    # dais and throne
    for i, (w, d) in enumerate(((3.6, 2.0), (3.1, 1.6), (2.6, 1.2))):
        _box((0, 2.9 + i * 0.12, 0.09 + i * 0.18), (w, d, 0.18), mats.marble("#c9b795"), 0.02)
    z = 0.54
    _box((0, 3.25, z + 0.25), (1.35, 0.8, 0.14), gold, 0.03)
    _box((0, 3.62, z + 0.85), (1.35, 0.1, 1.2), gold, 0.04)
    _box((0, 3.55, z + 0.82), (1.05, 0.06, 0.95), mats.cloth("#0f3d2e", 0.6, 600.0, "#d5a43c", "buti"), 0.03)
    _box((0, 3.2, z + 0.37), (1.15, 0.6, 0.12), mats.cloth("#7a1420", 0.6, 600.0, "#d5a43c", "buti"), 0.05)
    for s in (-1, 1):
        for yy in (2.9, 3.6):
            tube("post", [(s * 0.72, yy, z), (s * 0.72, yy, z + 2.15)], 0.035, gold)
            sphere("knob", (s * 0.72, yy, z + 2.18), 0.06, gold)
        sphere("orb", (s * 0.62, 2.88, z + 0.45), 0.09, gold, 24, 14)
    _box((0, 3.25, z + 2.12), (1.75, 1.0, 0.09), mats.cloth("#7a1420", 0.6, 600.0, "#d5a43c", "buti"), 0.03)
    for i in range(17):
        x = -0.82 + i * 0.1025
        sphere("tassel", (x, 2.75, z + 2.02), 0.028, gold, 8, 6, (1, 1, 2))
    # braziers
    for x, y in ((-2.2, 1.9), (2.2, 1.9), (-2.35, -1.2), (2.35, -1.2)):
        tube("stand", [(x, y, 0), (x, y, 1.0)], 0.035, gold)
        sphere("bowl", (x, y, 1.03), 0.17, gold, 32, 16, (1, 1, 0.45))
        for k in range(9):
            sphere("flame", (x + rng.uniform(-0.06, 0.06), y + rng.uniform(-0.06, 0.06), 1.12 + rng.uniform(0, 0.09)), 0.03, mats.emissive("#ff8a22", 14.0), 10, 8, (1, 1, 2.2))
        l = bpy.data.lights.new("fire", "POINT")
        l.energy = 45
        l.color = mats.lin("#ff9a3c")[:3]
        l.shadow_soft_size = 0.12
        o = bpy.data.objects.new("fire", l)
        bpy.context.scene.collection.objects.link(o)
        o.location = (x, y, 1.3)
    # lighting: warm key on the emperor, shaft of daylight from a high side window, cool fill
    rig.area((-2.2, -2.3, 3.2), (0, 0, 1.45), 110, 0.9, "#ffd9ac")
    rig.area((2.4, -2.6, 2.0), (0, 0, 1.3), 25, 1.8, "#aebfe8")
    rig.area((2.3, 1.3, 3.6), (0.0, 0.1, 1.5), 90, 0.45, "#ffbf74")
    rig.area((0, 1.6, 4.4), (0, 3.5, 1.2), 70, 1.2, "#ffc888")
