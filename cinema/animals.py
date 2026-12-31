"""Chetak and the war elephant: licensed rigged models (CC BY 4.0) plus original tack, caparison and howdah.

Horse:    "Bay Horse" by vinish.dev, CC BY 4.0 (recoloured, ears reshaped)
Elephant: "African Elephant Bull" by AnimalAnimator.com, CC BY 4.0 (ears reduced, dressed)
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

import mats
from human import _obj, _smooth_border, sphere, strands, tube

A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def follow(ob, rig, bone):
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    pb = rig.pose.bones[bone]
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    ob.matrix_parent_inverse = (rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))).inverted()
    ob.matrix_basis = mw


def set_action(rig, name):
    ad = rig.animation_data or rig.animation_data_create()
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    if name is None:
        ad.action = None
        for pb in rig.pose.bones:
            pb.matrix_basis.identity()
    else:
        ad.action = bpy.data.actions[name]
        if ad.action.slots:
            ad.action_slot = ad.action.slots[0]
    bpy.context.view_layer.update()


def set_time(frame):
    f = math.floor(frame)
    bpy.context.scene.frame_set(int(f), subframe=frame - f)


class Animal:
    pass


def _skinned_shell(a, name, keep, offset, mat, thickness=0.004, sub=1, trim=None, trim_r=0.008):
    """Fitted trapping: an offset copy of part of the animal's own surface, carrying its skin weights."""
    body = a.body
    me = body.data
    mw = body.matrix_world
    nm = mw.to_3x3()
    faces = []
    co = [mw @ v.co for v in me.vertices]
    no = [(nm @ Vector(me.vertex_normals[i].vector)).normalized() for i in range(len(co))]
    for p in me.polygons:
        vs = list(p.vertices)
        if all(keep(co[i], no[i]) for i in vs):
            faces.append(vs)
    if not faces:
        print("WARNING empty shell", name)
        return None
    order = sorted({i for f in faces for i in f})
    rm = {o: n for n, o in enumerate(order)}
    fs = [[rm[i] for i in f] for f in faces]
    verts = [co[i] + no[i] * offset for i in order]
    _smooth_border(verts, fs)
    o = _obj(name, verts, fs, mat)
    groups = {}
    for n, i in enumerate(order):
        for g in me.vertices[i].groups:
            gname = body.vertex_groups[g.group].name
            vg = groups.get(gname) or o.vertex_groups.new(name=gname)
            groups[gname] = vg
            vg.add([n], g.weight, "REPLACE")
    m = o.modifiers.new("arm", "ARMATURE")
    m.object = a.rig
    if thickness:
        so = o.modifiers.new("solid", "SOLIDIFY")
        so.thickness = thickness
        so.offset = 1
    if sub:
        s = o.modifiers.new("sub", "SUBSURF")
        s.levels = 1
        s.render_levels = sub
    if trim:
        count = {}
        for f in fs:
            for x, y in zip(f, f[1:] + f[:1]):
                k = (min(x, y), max(x, y))
                count[k] = count.get(k, 0) + 1
        tv, tf, src = [], [], []
        for (x, y), c in count.items():
            if c != 1:
                continue
            p, q = verts[x] + no[order[x]] * (thickness * 0.8), verts[y] + no[order[y]] * (thickness * 0.8)
            d = (q - p).normalized()
            u = d.orthogonal().normalized()
            w = d.cross(u)
            start = len(tv)
            for pt, idx in ((p - d * trim_r * 0.6, x), (q + d * trim_r * 0.6, y)):
                for k in range(6):
                    ang = k * math.pi / 3
                    tv.append(pt + (u * math.cos(ang) + w * math.sin(ang)) * trim_r)
                    src.append(order[idx])
            for k in range(6):
                nx = (k + 1) % 6
                tf.append([start + k, start + nx, start + 6 + nx, start + 6 + k])
        t = _obj(name + "_trim", tv, tf, trim)
        groups = {}
        for n, i in enumerate(src):
            for g in me.vertices[i].groups:
                gname = body.vertex_groups[g.group].name
                vg = groups.get(gname) or t.vertex_groups.new(name=gname)
                groups[gname] = vg
                vg.add([n], g.weight, "REPLACE")
        m = t.modifiers.new("arm", "ARMATURE")
        m.object = a.rig
    return o


def _tint(mat, sat, val, mul):
    """Recolour a textured material in place."""
    nt = mat.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    inp = b.inputs["Base Color"]
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = sat
    hsv.inputs["Value"].default_value = val
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    mx.inputs["B"].default_value = mul
    if inp.links:
        src = inp.links[0].from_socket
        nt.links.remove(inp.links[0])
        nt.links.new(src, hsv.inputs["Color"])
    else:
        hsv.inputs["Color"].default_value = inp.default_value
    nt.links.new(hsv.outputs["Color"], mx.inputs["A"])
    nt.links.new(mx.outputs["Result"], inp)


# ------------------------------------------------------------------ horse
def horse(saddle_cloth="#c2540f", coat_value=1.5):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(A, "horse", "bay-horse.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    a = Animal()
    a.rig = next(o for o in new if o.type == "ARMATURE")
    a.body = next(o for o in new if o.type == "MESH" and len(o.data.vertices) > 1000)
    for o in new:
        if o.type == "MESH" and o is not a.body:
            bpy.data.objects.remove(o)
    set_action(a.rig, None)
    for m in a.body.data.materials:
        n = m.name.split(".")[0]
        if n == "Coat":
            _tint(m, 0.06, coat_value, (0.74, 0.82, 0.96, 1))  # Chetak's "blue" grey
        elif n == "Hair":
            _tint(m, 0.1, 0.9, (0.55, 0.58, 0.66, 1))
    # Marwari ears: tips curl in toward each other
    vg = {g.index: g.name for g in a.body.vertex_groups}
    for side, sg in (("Ear_L", 1), ("Ear_R", -1)):
        ids = [v.index for v in a.body.data.vertices if any(vg[g.group] == side and g.weight > 0.35 for g in v.groups)]
        if not ids:
            continue
        cos = [a.body.data.vertices[i].co.copy() for i in ids]
        zs = [(a.body.matrix_world @ c).z for c in cos]
        lo, hi = min(zs), max(zs)
        cx = sum((a.body.matrix_world @ c).x for c in cos) / len(cos)
        inv = a.body.matrix_world.inverted()
        for i, c, z in zip(ids, cos, zs):
            t = (z - lo) / (hi - lo + 1e-6)
            w = a.body.matrix_world @ c
            w.x -= (cx if t > 0.2 else 0) * min(1.0, t * t * 1.25) * 0.92
            w.z += 0.02 * t
            a.body.data.vertices[i].co = inv @ w
    _tack(a, saddle_cloth)
    return a


def _tack(a, cloth_color):
    gold = mats.metal("#d8a640", 0.28, 90.0)
    leather = mats.leather("#3b140c", 0.45)
    cloth = mats.cloth(cloth_color, 0.75, 500.0, "#e8b23c", "buti")
    # saddle cloth with a deep scalloped edge and gold binding
    _skinned_shell(a, "blanket", lambda v, n: -0.2 < v.y < 0.5 and v.z > 1.12 + 0.05 * abs(math.sin(v.y * 22)) and n.z > -0.25 and abs(v.x) < 0.45, 0.016, cloth, 0.006, 1, gold, 0.008)
    _skinned_shell(a, "underpad", lambda v, n: -0.27 < v.y < 0.57 and v.z > 1.3 and n.z > -0.1, 0.01, mats.cloth("#5d1010", 0.8), 0.003, 1, gold, 0.006)
    _skinned_shell(a, "girth", lambda v, n: abs(v.y + 0.02) < 0.04 and v.z > 0.6, 0.026, leather, 0.006, 0)
    _skinned_shell(a, "breast", lambda v, n: v.y < -0.18 and abs(v.z - (1.2 + (v.y + 0.5) * 0.28)) < 0.035 and v.z > 0.95, 0.016, leather, 0.006, 1, gold, 0.005)
    _skinned_shell(a, "crupper", lambda v, n: v.y > 0.44 and abs(v.z - 1.33) < 0.028 and n.z > -0.5, 0.016, leather, 0.005, 1)
    # bridle: bands cut around the head
    me = a.body.data
    co = [a.body.matrix_world @ v.co for v in me.vertices]
    muzzle = min(co, key=lambda v: v.y)
    poll = a.rig.matrix_world @ a.rig.data.bones["Head"].head_local
    axis = Vector((0, muzzle.y, muzzle.z + 0.03)) - poll
    L2 = axis.length_squared

    def along(v):
        return (v - poll).dot(axis) / L2

    def on_head(v):
        t = along(v)
        return -0.15 < t < 1.1 and (v - (poll + axis * t)).length < 0.2

    _skinned_shell(a, "noseband", lambda v, n: on_head(v) and abs(along(v) - 0.74) < 0.04, 0.008, leather, 0.004, 1, gold, 0.003)
    _skinned_shell(a, "browband", lambda v, n: on_head(v) and abs(along(v) - 0.17) < 0.035, 0.009, mats.cloth("#8d1a14", 0.7), 0.004, 1, gold, 0.0035)
    side = axis.normalized().orthogonal()
    side = Vector((1, 0, 0))
    perp = axis.normalized().cross(side)
    _skinned_shell(a, "cheek", lambda v, n: on_head(v) and 0.12 < along(v) < 0.76 and abs(n.x) > 0.6 and abs((v - poll).dot(perp) - 0.0) < 0.02, 0.008, leather, 0.003, 1)
    a.muzzle_rest = poll + axis * 0.76
    # studs and tassels along the breast collar
    for k in range(9):
        t = (k - 4) / 4
        hits = [v for v in co if v.y < -0.18 and abs(v.x - t * 0.24) < 0.02 and abs(v.z - (1.2 + (v.y + 0.5) * 0.28)) < 0.02]
        if not hits:
            continue
        p = min(hits, key=lambda v: v.y) + Vector((t * 0.012, -0.03, 0))
        follow(sphere("medal", p, 0.024, gold, 16, 8, (1, 0.5, 1)), a.rig, "Chest")
        follow(strands("tassel", [[p + Vector((math.cos(j) * 0.008, math.sin(j) * 0.008, -0.02)), p + Vector((math.cos(j) * 0.022, math.sin(j) * 0.022 - 0.004, -0.11))] for j in range(14)], 0.0022, mats.cloth("#a3160f", 0.8)), a.rig, "Chest")
    # seat, pommel and cantle
    top = max(v.z for v in co if abs(v.x) < 0.04 and abs(v.y - 0.1) < 0.06)
    a.seat = Vector((0, 0.1, top + 0.085))
    seat = sphere("seat", (0, 0.1, top + 0.035), 1.0, leather, 32, 16, (0.17, 0.27, 0.05))
    follow(seat, a.rig, "Spine")
    for y, h, r in ((-0.14, 0.085, 0.028), (0.36, 0.105, 0.034)):
        arc = [Vector((math.sin(t) * 0.17, y, top - 0.005 + math.cos(t) ** 2 * h)) for t in [(-1.45 + i * 0.29) for i in range(11)]]
        follow(tube("bow", arc, r, leather, res=4), a.rig, "Spine")
        follow(tube("bowtrim", [p + Vector((0, -0.002 if y < 0 else 0.002, r * 0.9)) for p in arc], 0.008, gold), a.rig, "Spine")
    for s in (1, -1):
        st = Vector((s * 0.39, -0.06, 0.93))
        follow(tube("stirrup_leather", [(s * 0.17, 0.08, top + 0.02), (s * 0.37, 0.02, 1.42), (st.x, st.y, st.z + 0.06)], 0.009, leather), a.rig, "Spine")
        follow(tube("stirrup", [st + Vector((0, math.sin(t) * 0.055, math.cos(t) * 0.055)) for t in [i / 24 * 2 * math.pi for i in range(24)]], 0.008, gold, cyclic=True), a.rig, "Spine")


# ------------------------------------------------------------------ elephant
def elephant(cloth_color="#7c140f"):
    path = os.path.join(A, "elephant", "elephant.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("African_Elephant_Male") or n.startswith("Eye_")]
        dst.actions = src.actions
    a = Animal()
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    a.rig = next(o for o in dst.objects if o.type == "ARMATURE")
    a.body = next(o for o in dst.objects if o.type == "MESH" and o.name.startswith("African_Elephant_Male"))
    set_action(a.rig, None)
    # smaller ears, closer to an Indian elephant's outline
    for side in ("L", "R"):
        pb = a.rig.pose.bones["DEF-ear_root." + side]
        a.ears = getattr(a, "ears", []) + [pb]
    bpy.context.view_layer.update()
    _caparison(a, cloth_color)
    return a


def shrink_ears(a, k=0.66):
    for pb in a.ears:
        pb.scale = (k, k, k)
    bpy.context.view_layer.update()


def _caparison(a, color):
    gold = mats.metal("#d8a640", 0.3, 50.0)
    cloth = mats.cloth(color, 0.72, 260.0, "#dba832", "buti")
    green = mats.cloth("#14402c", 0.75, 260.0, "#dba832", "stripe")
    # body cloth with a deep pointed hem
    _skinned_shell(a, "jhool", lambda v, n: -0.72 < v.y < 0.92 and v.z > 1.62 + 0.22 * abs(math.sin(v.y * 7.5)) and n.z > -0.35, 0.035, cloth, 0.012, 1, gold, 0.022)
    _skinned_shell(a, "jhool_mid", lambda v, n: -0.55 < v.y < 0.72 and v.z > 2.35 and n.z > -0.1, 0.055, green, 0.01, 1, gold, 0.016)
    _skinned_shell(a, "head_cloth", lambda v, n: v.y < -1.72 and v.z > 2.2 and abs(v.x) < 0.34 - max(0, 2.75 - v.z) * 0.32 and n.y < -0.35, 0.02, cloth, 0.008, 1, gold, 0.016)
    for z, name in ((0.52, "anklet"), (0.34, "anklet2")):
        _skinned_shell(a, name, lambda v, n, z=z: abs(v.z - z) < 0.05 and v.y > -1.6 and abs(n.z) < 0.75, 0.018, gold, 0.012, 1)
    _skinned_shell(a, "girth", lambda v, n: abs(v.y - 0.02) < 0.06 and v.z > 1.0, 0.06, mats.leather("#3a1b0e"), 0.012, 0)
    me = a.body.data
    co = [a.body.matrix_world @ v.co for v in me.vertices]
    # hanging bells along the hem
    for s in (1, -1):
        for k in range(11):
            y = -0.66 + k * 0.155
            z = 1.62 + 0.22 * abs(math.sin(y * 7.5))
            cand = [v for v in co if abs(v.y - y) < 0.07 and abs(v.z - z) < 0.09 and v.x * s > 0.3]
            if not cand:
                continue
            x = max(v.x * s for v in cand) * s
            p = Vector((x + s * 0.06, y, z - 0.07))
            follow(sphere("bell", p, 0.04, gold, 12, 8, (1, 1, 1.15)), a.rig, "DEF-spine_02")
    # forehead medallion
    cand = [v for v in co if abs(v.x) < 0.06 and abs(v.z - 2.72) < 0.08 and v.y < -1.7]
    if cand:
        p = min(cand, key=lambda v: v.y) + Vector((0, -0.055, 0))
        follow(sphere("medallion", p, 0.11, gold, 32, 16, (1, 0.3, 1.25)), a.rig, "DEF-head")
        follow(sphere("medallion_stone", p + Vector((0, -0.035, 0)), 0.05, mats.gem("#0d5c3a"), 24, 12, (1, 0.6, 1.25)), a.rig, "DEF-head")
    _howdah(a, max(v.z for v in co if abs(v.x) < 0.1 and -0.5 < v.y < 0.7))


def _box(name, c, s, mat, bevel=0.015):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2])) + Vector(c)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat)
    b = o.modifiers.new("bevel", "BEVEL")
    b.width = bevel
    b.segments = 3
    return o


def _howdah(a, back_z):
    gold = mats.metal("#d8a640", 0.3, 60.0)
    wood = mats.leather("#4a2210", 0.3)
    red = mats.cloth("#7c140f", 0.7, 300.0, "#dba832", "buti")
    f = back_z - 0.14
    a.howdah_floor = f
    pad = _box("gadda", (0, 0.05, f - 0.16), (0.9, 1.22, 0.24), mats.cloth("#5d1010", 0.85), 0.11)
    parts = [pad, _box("floor", (0, 0.05, f), (1.02, 1.3, 0.1), wood),
             _box("cushion", (0, 0.2, f + 0.13), (0.8, 0.7, 0.16), mats.cloth("#14402c", 0.7), 0.05)]
    for s in (1, -1):
        parts.append(_box("side", (s * 0.52, 0.05, f + 0.2), (0.05, 1.3, 0.34), wood))
        parts.append(_box("rail", (s * 0.52, 0.05, f + 0.39), (0.075, 1.36, 0.05), gold))
        for k in range(7):
            y = -0.5 + k * 0.183
            parts.append(sphere("boss", (s * 0.553, y, f + 0.2), 0.052, gold, 16, 8, (0.35, 1, 1.3)))
    parts.append(_box("front", (0, -0.6, f + 0.17), (1.05, 0.05, 0.3), wood))
    parts.append(_box("frontrail", (0, -0.6, f + 0.33), (1.09, 0.075, 0.05), gold))
    parts.append(_box("back", (0, 0.7, f + 0.38), (1.05, 0.07, 0.72), red, 0.04))
    parts.append(_box("backrail", (0, 0.7, f + 0.76), (1.1, 0.09, 0.05), gold))
    for x in (-0.5, 0.5):
        for y in (-0.56, 0.68):
            parts.append(tube("post", [(x, y, f), (x, y, f + 1.5)], 0.024, gold, res=4))
            parts.append(sphere("knob", (x, y, f + 0.42), 0.05, gold, 16, 8))
    # domed chhatri canopy with scalloped valance
    NA, NR = 72, 10
    verts, faces = [], []
    cy = 0.06
    for j in range(NR + 1):
        t = j / NR
        for i in range(NA):
            u = 2 * math.pi * i / NA
            r = math.cos(t * math.pi / 2)
            ribs = 1 + 0.035 * abs(math.sin(u * 6))
            verts.append(Vector((0.68 * r * math.cos(u) * ribs, cy + 0.82 * r * math.sin(u) * ribs, f + 1.5 + 0.42 * math.sin(t * math.pi / 2) ** 1.3)))
    for j in range(NR):
        for i in range(NA):
            x, y = j * NA + i, j * NA + (i + 1) % NA
            faces.append([x, y, y + NA, x + NA])
    dome = _obj("chhatri", verts, faces, red)
    dome.modifiers.new("solid", "SOLIDIFY").thickness = 0.012
    parts.append(dome)
    vv, vf = [], []
    for i in range(NA * 2 + 1):
        u = math.pi * i / NA
        top = Vector((0.69 * math.cos(u), cy + 0.83 * math.sin(u), f + 1.5))
        vv += [top, top + Vector((0, 0, -0.09 - 0.07 * abs(math.sin(u * 9))))]
    for i in range(NA * 2):
        vf.append([i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2])
    parts.append(_obj("valance", vv, vf, mats.cloth("#14402c", 0.7, 300.0, "#dba832", "buti")))
    parts.append(tube("canopy_rim", [vv[i * 2] for i in range(NA * 2)], 0.018, gold, cyclic=True))
    parts.append(sphere("finial", (0, cy, f + 1.98), 0.08, gold, 24, 12))
    parts.append(tube("spike", [(0, cy, f + 2.02), (0, cy, f + 2.2)], 0.018, gold, [1, 0.1]))
    for p in parts:
        follow(p, a.rig, "DEF-spine_02")
