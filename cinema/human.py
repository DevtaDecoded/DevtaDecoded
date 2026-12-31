"""Builds distinct, rigged, costumed humans from the MakeHuman CC0 base mesh.

Faces are artistic interpretations made with MakeHuman morph targets; they are NOT verified likenesses.
"""
import json
import math
import os
import random

import bpy
from mathutils import Matrix, Vector, noise as mnoise
from mathutils.bvhtree import BVHTree

import mats

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "makehuman")


# --------------------------------------------------------------------------- base data
def _load_base():
    verts, faces, groups = [], [], {}
    g = None
    with open(os.path.join(ASSETS, "base.obj")) as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == "v":
                verts.append(Vector((float(p[1]), float(p[2]), float(p[3]))))
            elif p[0] == "g":
                g = p[1]
            elif p[0] == "f":
                idx = [int(t.split("/")[0]) - 1 for t in p[1:]]
                faces.append((g, idx))
                groups.setdefault(g, set()).update(idx)
    return verts, faces, groups


def _target(path):
    out = []
    with open(os.path.join(ASSETS, "targets", path + ".target")) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            p = line.split()
            out.append((int(p[0]), Vector((float(p[1]), float(p[2]), float(p[3])))))
    return out


BASE_V, BASE_F, BASE_G = _load_base()
SKEL = json.load(open(os.path.join(ASSETS, "rigs", "default.mhskel")))
WEIGHTS = json.load(open(os.path.join(ASSETS, "rigs", "default_weights.mhw")))["weights"]


def _obj(name, verts, faces, mat=None, smooth=True, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(o)
    if mat:
        o.data.materials.append(mat)
    return o


def tube(name, pts, radius, mat, taper=None, res=2, cyclic=False):
    """Bevelled poly-curve. taper: per-point radius multipliers."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1)
        sp.points[i].radius = taper[i] if taper else 1.0
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    cu.materials.append(mat)
    return o


def strands(name, strand_list, radius, mat):
    """Many tapered hair strands in one curve object."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 0
    for pts in strand_list:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        n = len(pts)
        for i, p in enumerate(pts):
            sp.points[i].co = (p[0], p[1], p[2], 1)
            sp.points[i].radius = max(0.12, 1.0 - (i / (n - 1)) ** 1.6)
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    cu.materials.append(mat)
    return o


def sphere(name, center, r, mat, seg=16, rings=10, scale=(1, 1, 1)):
    verts, faces = [], []
    for j in range(rings + 1):
        t = math.pi * j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append(Vector(center) + Vector((r * math.sin(t) * math.cos(a) * scale[0], r * math.sin(t) * math.sin(a) * scale[1], r * math.cos(t) * scale[2])))
    for j in range(rings):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            faces.append([a, a + seg, b + seg, b])
    return _obj(name, verts, faces, mat)


def bez(p0, p1, p2, p3, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        u = 1 - t
        out.append(p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3)
    return out


def _smooth_border(verts, faces, iterations=7):
    """Garment hems follow the body's polygon grid; relax the open edge so it reads as a cut, not a staircase."""
    count = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            count[k] = count.get(k, 0) + 1
    nb = {}
    for (a, b), c in count.items():
        if c == 1:
            nb.setdefault(a, []).append(b)
            nb.setdefault(b, []).append(a)
    for _ in range(iterations):
        new = {i: verts[i] * 0.4 + sum((verts[j] for j in n), Vector()) * (0.6 / len(n)) for i, n in nb.items() if len(n) == 2}
        for i, v in new.items():
            verts[i] = v


# --------------------------------------------------------------------------- human
class Human:
    def __init__(self, spec):
        self.spec = spec
        self.name = spec["name"]
        self.rng = random.Random(spec.get("seed", 1))
        self._morph()
        self._armature()
        self._body()
        self._eyes()

    # ---- geometry
    def _morph(self):
        co = [v.copy() for v in BASE_V]
        for path, w in self.spec["targets"].items():
            for i, d in _target(path):
                co[i] += d * w
        body = BASE_G["body"]
        ys = [co[i].y for i in body]
        k = self.spec["height"] / (max(ys) - min(ys))
        ground = min(ys)
        # MakeHuman (y-up, faces +z, decimetres) -> Blender (z-up, faces -y, metres)
        self.V = [Vector((v.x * k, -v.z * k, (v.y - ground) * k)) for v in co]
        self.k = k

    def joint(self, name):
        ids = SKEL["joints"][name]
        s = Vector((0, 0, 0))
        for i in ids:
            s += self.V[i]
        return s / len(ids)

    def centroid(self, group):
        ids = BASE_G[group]
        s = Vector((0, 0, 0))
        for i in ids:
            s += self.V[i]
        return s / len(ids)

    def _armature(self):
        arm = bpy.data.armatures.new(self.name + "_rig")
        ob = bpy.data.objects.new(self.name + "_rig", arm)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        eb = arm.edit_bones
        for n, b in SKEL["bones"].items():
            e = eb.new(n)
            e.head = self.joint(b["head"])
            e.tail = self.joint(b["tail"])
            if (e.tail - e.head).length < 0.002:
                e.tail = e.head + Vector((0, 0, 0.004))
        for n, b in SKEL["bones"].items():
            if b["parent"]:
                eb[n].parent = eb[b["parent"]]
        bpy.ops.object.mode_set(mode="OBJECT")
        self.rig = ob
        dom = {}
        for bone, lst in WEIGHTS.items():
            for i, w in lst:
                if w > dom.get(i, (0, ""))[0]:
                    dom[i] = (w, bone)
        self.dom = {i: b for i, (w, b) in dom.items()}

    def _skin_weights(self, ob, index_map=None):
        """index_map: new vertex index -> base index."""
        rev = {}
        if index_map is None:
            index_map = range(len(self.V))
        for new, old in enumerate(index_map):
            rev.setdefault(old, []).append(new)
        for bone, lst in WEIGHTS.items():
            vg = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
            for i, w in lst:
                for new in rev.get(i, ()):
                    vg.add([new], w, "REPLACE")
        mod = ob.modifiers.new("arm", "ARMATURE")
        mod.object = self.rig
        ob.parent = self.rig

    def _weight_field(self, names, scale=1.0):
        """Per-vertex 0..1 field from how far a set of morph targets moves each vertex."""
        f = {}
        for n in names:
            d = _target(n)
            mx = max(v.length for _, v in d) or 1
            for i, v in d:
                f[i] = max(f.get(i, 0.0), min(1.0, v.length / mx * scale))
        return f

    def _body(self):
        sp = self.spec
        faces = [f for g, f in BASE_F if g == "body"]
        used = sorted({i for f in faces for i in f})
        remap = {o: n for n, o in enumerate(used)}
        verts = [self.V[i] for i in used]
        fs = [[remap[i] for i in f] for f in faces]
        skin = mats.skin(self.name, sp["skin"], sp.get("seed", 0))
        body = _obj(self.name + "_body", verts, fs, skin)
        self.body = body
        lips = self._weight_field(["mouth/mouth-lowerlip-volume-incr", "mouth/mouth-upperlip-volume-incr"], 1.9)
        flush = self._weight_field(["nose/nose-volume-incr", "cheek/l-cheek-volume-incr", "cheek/r-cheek-volume-incr"], 0.8)
        eye_z = self.centroid("helper-l-eye").z
        mouth = self.joint(SKEL["bones"]["oris05"]["head"]) if "oris05" in SKEL["bones"] else None
        stub_k = sp.get("stubble", 0.5)
        attr = body.data.color_attributes.new("mask", "FLOAT_COLOR", "POINT")
        for n, o in enumerate(used):
            v = self.V[o]
            stub = 0.0
            if mouth is not None and self.dom.get(o, "") in ("head", "jaw", "oris01", "oris02", "oris05", "oris06", "oris07.L", "oris07.R", "special01", "risorius02.L", "risorius02.R", "risorius03.L", "risorius03.R", "special04"):
                if v.z < mouth.z + 0.028 and v.z > mouth.z - 0.09 and v.y < -0.02:
                    stub = stub_k
            attr.data[n].color = (lips.get(o, 0.0) ** 1.6, stub * (1 - lips.get(o, 0.0)), flush.get(o, 0.0), 1.0)
        self._skin_weights(body, used)
        sub = body.modifiers.new("sub", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 2
        self.used = used
        self.eye_z = eye_z

    def _eyes(self):
        m = mats.eye()
        self.eyes = []
        for side in ("l", "r"):
            ids = list(BASE_G["helper-%s-eye" % side])
            c = self.centroid("helper-%s-eye" % side)
            r = sum((self.V[i] - c).length for i in ids) / len(ids) * 0.985
            o = sphere(self.name + "_eye_" + side, c, r, m, 40, 28)
            att = o.data.color_attributes.new("col", "FLOAT_COLOR", "POINT")
            fwd = Vector((0, -1, 0))
            for i, v in enumerate(o.data.vertices):
                a = math.degrees((v.co - c).angle(fwd))
                col = mats.lin("#0a0705") if a < 11 else mats.lin("#2b170b") if a < 24 else mats.lin("#1a0f09") if a < 29 else mats.lin("#b9a99c")
                att.data[i].color = col
            # rotate the sphere so its poles do not sit at the iris
            self.follow(o, "eye.%s" % side.upper())
            self.eyes.append(o)
        # lashes come with the base mesh
        lash = mats.hair("#120c09")
        for side in ("l", "r"):
            for n in (1, 2):
                g = "helper-%s-eyelashes-%d" % (side, n)
                fs = [f for gg, f in BASE_F if gg == g]
                if not fs:
                    continue
                upper = []
                ids = sorted({i for f in fs for i in f})
                zs = sum(self.V[i].z for i in ids) / len(ids)
                if zs < self.centroid("helper-%s-eye" % side).z - 0.004:
                    continue
                edge = sorted(ids, key=lambda i: self.V[i].x)
                pts = [self.V[i] for i in edge]
                lst = []
                for i in range(0, len(pts), 1):
                    p = pts[i]
                    lst.append([p, p + Vector((0, -0.0035, 0.0006)), p + Vector((0, -0.006, 0.003))])
                o = strands(g, lst, 0.00022, lash)
                self.follow(o, "head")

    # ---- attach rigid things to a bone, keeping their rest placement
    def follow(self, ob, bone):
        bpy.context.view_layer.update()
        mw = ob.matrix_world.copy()
        ob.parent = self.rig
        ob.parent_type = "BONE"
        ob.parent_bone = bone
        pb = self.rig.pose.bones[bone]
        ob.matrix_parent_inverse = (self.rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))).inverted()
        ob.matrix_basis = mw

    # ---- garments: offset shells of the body, skinned with the same weights
    def shell(self, name, keep, offset, mat, thickness=0.0, sub=1, trim=None, trim_r=0.004, wrinkle=0.0):
        body = self.body.data
        normals = [Vector(body.vertex_normals[i].vector) for i in range(len(body.vertices))]
        faces, bidx = [], {}
        for p in body.polygons:
            vs = list(p.vertices)
            if all(keep(self.used[i], self.V[self.used[i]], normals[i]) for i in vs):
                faces.append(vs)
        if not faces:
            return None
        order = sorted({i for f in faces for i in f})
        rm = {o: n for n, o in enumerate(order)}
        verts = []
        for i in order:
            v = self.V[self.used[i]]
            off = offset
            if wrinkle:
                off += mnoise.noise(v * 38) * wrinkle + mnoise.noise(v * 11) * wrinkle
            verts.append(v + normals[i] * off)
        fs = [[rm[i] for i in f] for f in faces]
        _smooth_border(verts, fs)
        ob = _obj(self.name + "_" + name, verts, fs, mat)
        base_idx = [self.used[i] for i in order]
        self._skin_weights(ob, base_idx)
        if thickness:
            so = ob.modifiers.new("solid", "SOLIDIFY")
            so.thickness = thickness
            so.offset = 1
        if sub:
            s = ob.modifiers.new("sub", "SUBSURF")
            s.levels = 1
            s.render_levels = sub
        if trim:
            count = {}
            for f in fs:
                for a, b in zip(f, f[1:] + f[:1]):
                    k = (min(a, b), max(a, b))
                    count[k] = count.get(k, 0) + 1
            self.edge_piping(name + "_trim", [(verts[a], verts[b], base_idx[a], base_idx[b]) for (a, b), c in count.items() if c == 1], trim_r, trim, thickness)
        return ob

    def edge_piping(self, name, edges, r, mat, lift):
        verts, faces, src = [], [], []
        for a, b, ia, ib in edges:
            d = (b - a).normalized()
            u = d.orthogonal().normalized()
            w = d.cross(u)
            start = len(verts)
            for p, i in ((a - d * r * 0.6, ia), (b + d * r * 0.6, ib)):
                out = Vector((p.x, p.y, 0)).normalized() * lift * 0.7
                for k in range(6):
                    ang = k * math.pi / 3
                    verts.append(p + out + (u * math.cos(ang) + w * math.sin(ang)) * r)
                    src.append(i)
            for k in range(6):
                n = (k + 1) % 6
                faces.append([start + k, start + n, start + 6 + n, start + 6 + k])
        ob = _obj(self.name + "_" + name, verts, faces, mat)
        self._skin_weights(ob, src)
        return ob

    def bones_of(self, i):
        return self.dom.get(i, "")

    def is_part(self, i, *prefixes):
        b = self.bones_of(i)
        return any(b.startswith(p) for p in prefixes)

    def surface(self):
        """BVH of the rest-pose body for fitting accessories."""
        if not hasattr(self, "_bvh"):
            me = self.body.data
            self._bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
        return self._bvh

    def front(self, x, z, off=0.0):
        hit = self.surface().ray_cast(Vector((x, -1.5, z)), Vector((0, 1, 0)))
        if hit[0] is None:
            return Vector((x, -0.1 - off, z))
        return hit[0] + Vector((0, -off, 0))

    def radial(self, center, direction, off=0.0):
        d = direction.normalized()
        hit = self.surface().ray_cast(center + d * 1.0, -d)
        if hit[0] is None:
            return center + d * 0.1
        return hit[0] + d * off

    # ---- posing: aim or rotate bones in world space
    def aim(self, bone, direction, child=None):
        bpy.context.view_layer.update()
        pb = self.rig.pose.bones[bone]
        head = pb.head.copy()
        tip = self.rig.pose.bones[child].head.copy() if child else pb.tail.copy()
        q = (tip - head).rotation_difference(Vector(direction).normalized())
        pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ pb.matrix

    def turn(self, bone, axis, deg):
        bpy.context.view_layer.update()
        pb = self.rig.pose.bones[bone]
        head = pb.head.copy()
        R = Matrix.Rotation(math.radians(deg), 4, Vector(axis))
        pb.matrix = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ pb.matrix

    def arm(self, side, upper, fore, hand=None):
        self.aim("upperarm01." + side, upper, "lowerarm01." + side)
        self.aim("lowerarm01." + side, fore, "wrist." + side)
        if hand:
            self.aim("wrist." + side, hand, "finger3-1." + side)

    def leg(self, side, thigh, shin, foot=None):
        self.aim("upperleg01." + side, thigh, "lowerleg01." + side)
        self.aim("lowerleg01." + side, shin, "foot." + side)
        if foot:
            self.aim("foot." + side, foot)

    def curl(self, side, deg):
        for f in range(1, 6):
            for j in range(1, 4):
                n = "finger%d-%d.%s" % (f, j, side)
                pb = self.rig.pose.bones.get(n)
                if not pb:
                    continue
                k = 0.45 if f == 1 else 1.0
                pb.rotation_mode = "XYZ"
                pb.rotation_euler.x += math.radians(deg * k)

    def world(self, bone, at="head"):
        bpy.context.view_layer.update()
        pb = self.rig.pose.bones[bone]
        return self.rig.matrix_world @ (pb.head if at == "head" else pb.tail)


# --------------------------------------------------------------------------- face hair
def face_hair(h, style, color="#141010", grey=None):
    """Moustache, brows, sideburns (and beard) as real tapered strands rooted on the face."""
    rng = h.rng
    mat = mats.hair(color)
    nose = h.joint(SKEL["bones"]["oris05"]["head"])
    lips_field = h._weight_field(["mouth/mouth-upperlip-volume-incr"], 1.6)
    lip_pts = [h.V[i] for i, w in lips_field.items() if w > 0.45]
    lip_top = max(p.z for p in lip_pts if abs(p.x) > 0.006 and abs(p.x) < 0.014)
    half = max(abs(p.x) for p in lip_pts)
    lst = []
    upturn = {"rajput": 0.03, "mughal": -0.012, "commander": 0.012}[style]
    reach = {"rajput": 0.04, "mughal": 0.026, "commander": 0.028}[style]
    count = {"rajput": 850, "mughal": 450, "commander": 650}[style]
    for _ in range(count):
        s = 1 if rng.random() < 0.5 else -1
        u = rng.random()
        x = s * (0.0015 + u * half * 0.95)
        z = lip_top + 0.0015 + rng.random() * 0.009 * (1 - u * 0.5) - (u ** 3) * 0.006
        p0 = h.front(x, z, 0.0006)
        tip_x = s * (half + reach * (0.55 + 0.45 * rng.random()))
        droop = lip_top - 0.012
        end = Vector((tip_x, h.front(s * half, lip_top - 0.004).y + 0.014, droop + upturn + rng.uniform(-0.004, 0.004)))
        p1 = p0 + Vector((s * 0.008, -0.006, -0.003))
        p2 = Vector((s * (half + 0.006), h.front(s * half, lip_top - 0.004).y - 0.004, droop - 0.004 + rng.uniform(-0.003, 0.002)))
        full = bez(p0, p1, p2, end, 9)
        cut = 9 if u > 0.25 or rng.random() < 0.35 else 5
        lst.append(full[:cut])
    o = strands(h.name + "_moustache", lst, 0.00033, mat)
    h.follow(o, "head")

    # brows
    lst = []
    for side, sg in (("l", 1), ("r", -1)):
        c = h.centroid("helper-%s-eye" % side)
        for _ in range(230):
            u = rng.random()
            x = c.x - sg * 0.019 + sg * u * 0.043
            arch = math.sin(min(1.0, u * 1.25) * math.pi * 0.8) * 0.006
            z = c.z + 0.017 + arch + rng.gauss(0, 0.0018) * (1 - 0.5 * u)
            p0 = h.front(x, z, 0.0004)
            p2 = h.front(x + sg * 0.008, z + 0.002 - u * 0.004, 0.0016)
            lst.append([p0, (p0 + p2) / 2 + Vector((0, -0.0012, 0)), p2])
    o = strands(h.name + "_brows", lst, 0.00024, mat)
    h.follow(o, "head")

    # sideburns and hair below the turban
    lst = []
    head_c = (h.centroid("helper-l-eye") + h.centroid("helper-r-eye")) / 2 + Vector((0, 0.085, 0))
    for _ in range(2600):
        a = rng.uniform(math.radians(68), math.radians(292))  # 180 deg = back of head
        z = h.eye_z + rng.uniform(-0.035, 0.05)
        d = Vector((math.sin(a), -math.cos(a), 0))
        back = -math.cos(a) > 0.3
        if not back and not (abs(math.degrees(a) - 90) < 16 or abs(math.degrees(a) - 270) < 16):
            continue
        if back and abs(math.sin(a)) > 0.86 and abs(z - h.eye_z) < 0.035:
            continue  # keep ears clear
        c = Vector((head_c.x, head_c.y, z))
        p0 = h.radial(c, d, 0.0005)
        ln = 0.03 if back else 0.017
        p1 = h.radial(c - Vector((0, 0, ln * 0.5)), d, 0.005)
        p2 = p1 + Vector((0, 0, -ln * 0.5)) + d * 0.002
        lst.append([p0, p1, p2])
    o = strands(h.name + "_hair", lst, 0.00032, mats.hair(grey or color))
    h.follow(o, "head")

    if style == "commander":
        lst = []
        mouth_low = lip_top - 0.017
        for _ in range(2200):
            x = rng.uniform(-0.05, 0.05)
            z = rng.uniform(mouth_low - 0.038, mouth_low - 0.004) + abs(x) * 0.28
            p0 = h.front(x, z, 0.0003)
            lst.append([p0, p0 + Vector((x * 0.04, -0.0035, -0.002)), p0 + Vector((x * 0.1, -0.005, -0.007))])
        o = strands(h.name + "_beard", lst, 0.00028, mats.hair("#2a241f"))
        h.follow(o, "jaw")


# --------------------------------------------------------------------------- turban
def turban(h, color, accent=None, pattern=None, style="rajput", jewel="#9c1020"):
    """Wrapped-cloth turban fitted to this head: overlapping pleated bands over a padded form."""
    eyes = (h.centroid("helper-l-eye") + h.centroid("helper-r-eye")) / 2
    top = max(h.V[i].z for i in BASE_G["body"])
    cen = Vector((0, eyes.y + 0.082, eyes.z + 0.05))
    NA, NV = 72, 40
    rim_front = eyes.z + (0.040 if style != "mughal" else 0.038)
    rim_back = eyes.z + 0.004
    bulk = {"rajput": 0.031, "mughal": 0.024, "commander": 0.022}[style]
    crown = top + {"rajput": 0.052, "mughal": 0.045, "commander": 0.03}[style]

    def base_r(a, z):
        d = Vector((math.sin(a), -math.cos(a), 0))  # a=0 is the face
        zz = min(z, top - 0.028)
        p = h.radial(Vector((cen.x, cen.y, zz)), d, 0.0)
        r = (Vector((p.x, p.y, 0)) - Vector((cen.x, cen.y, 0))).length
        return min(r, 0.125)

    cache = [[base_r(2 * math.pi * i / NA, rim_back + (top - rim_back) * j / 8) for j in range(9)] for i in range(NA)]
    # smooth so ears do not bump through the cloth
    for _ in range(4):
        cache = [[(cache[i - 1][j] + cache[i][j] * 2 + cache[(i + 1) % NA][j]) / 4 for j in range(9)] for i in range(NA)]

    def pos(i, t, extra=0.0):
        a = 2 * math.pi * i / NA
        front = (1 + math.cos(a)) / 2
        z0 = rim_back + (rim_front - rim_back) * front ** 0.7
        tilt = 0.014 * math.sin(a) if style == "rajput" else 0.0
        z1 = crown + tilt
        # profile: rise, then fold in toward the crown
        rise = math.sin(min(t, 1.0) * math.pi / 2)
        z = z0 + (z1 - z0) * (rise ** 1.15 if t < 1 else 1)
        jj = max(0.0, min(8.0, (z - rim_back) / (top - rim_back) * 8))
        j0 = int(min(jj, 7))
        rr = cache[i % NA][j0] + (cache[i % NA][j0 + 1] - cache[i % NA][j0]) * (jj - j0)
        rr = max(rr, 0.085)
        close = math.cos(max(0.0, t - 0.45) / 0.55 * math.pi / 2) ** 0.75 if t > 0.45 else 1.0
        swell = bulk * (0.45 + 0.75 * math.sin(min(1.0, t * 1.15) * math.pi))
        r = (rr + swell + extra) * close
        return Vector((cen.x + math.sin(a) * r, cen.y - math.cos(a) * r, z + extra * t))

    cloth = mats.cloth(color, 0.78, 700.0, accent, pattern)
    # padded form with crossing pleats
    verts, faces = [], []
    for j in range(NV + 1):
        t = j / NV
        for i in range(NA):
            a = 2 * math.pi * i / NA
            w = math.sin(t * math.pi * 2 * 4.2 + 2 * math.sin(a) + a)
            w2 = math.sin(t * math.pi * 2 * 3.1 - a * 2 + 1.3)
            fold = 0.0045 * (abs(w) ** 0.5 - 0.6) + 0.002 * (w2) + 0.0025 * mnoise.noise(Vector((a * 3, t * 22, 0)))
            verts.append(pos(i, t, fold * (1 - t * 0.6)))
    for j in range(NV):
        for i in range(NA):
            a, b = j * NA + i, j * NA + (i + 1) % NA
            faces.append([a, b, b + NA, a + NA])
    o = _obj(h.name + "_turban", verts, faces, cloth)
    s = o.modifiers.new("sub", "SUBSURF")
    s.render_levels = 2
    h.follow(o, "head")
    parts = [o]
    # raised wraps lying diagonally across the form
    wraps = 7 if style != "commander" else 5
    for k in range(wraps):
        phase = k / wraps * math.pi * 2
        sgn = 1 if k % 2 == 0 else -1
        base_t = 0.06 + 0.66 * (k / wraps)
        band_v, band_f = [], []
        width = 0.11
        for i in range(NA + 1):
            a = 2 * math.pi * i / NA
            mid = base_t + 0.1 * sgn * math.sin(a + phase * 0.5)
            for c in range(7):
                q = c / 6
                tt = max(0.015, min(0.96, mid + (q - 0.5) * width))
                lift = 0.0026 + 0.0042 * math.sin(q * math.pi) + 0.0016 * math.sin(q * math.pi * 5 + a * 3)
                band_v.append(pos(i % NA, tt, lift * (0.3 + 0.7 * math.sin(q * math.pi) ** 0.3)))
        for i in range(NA):
            for c in range(6):
                v0 = i * 7 + c
                band_f.append([v0, v0 + 7, v0 + 8, v0 + 1])
        b = _obj(h.name + "_wrap%d" % k, band_v, band_f, cloth)
        so = b.modifiers.new("solid", "SOLIDIFY")
        so.thickness = 0.0022
        h.follow(b, "head")
        parts.append(b)
    gold = mats.metal("#d8a640", 0.25, 120.0)
    front_i = 0
    if style in ("rajput", "commander"):
        # sarpech: jewelled ornament pinned at the front
        p = pos(front_i, 0.34, 0.014)
        for o2 in (sphere("sarpech", p, 0.016, gold, scale=(1.0, 0.35, 1.25)), sphere("stone", p + Vector((0, -0.006, 0)), 0.0085, mats.gem(jewel), scale=(1, 0.7, 1.2))):
            h.follow(o2, "head")
        for k in range(9):
            a = math.radians(-60 + k * 15)
            h.follow(sphere("pl", p + Vector((math.sin(a) * 0.024, -0.002, math.cos(a) * 0.028 - 0.004)), 0.0033, mats.pearl()), "head")
    if style == "mughal":
        p = pos(front_i, 0.4, 0.012)
        h.follow(sphere("boss", p, 0.019, gold, scale=(1, 0.35, 1.2)), "head")
        h.follow(sphere("ruby", p + Vector((0, -0.007, 0)), 0.01, mats.gem("#8d0f22"), scale=(1, 0.7, 1.25)), "head")
        # kalgi plume
        lst = []
        for _ in range(130):
            q = p + Vector((0, 0.002, 0.012))
            sx = h.rng.uniform(-1, 1)
            lst.append(bez(q, q + Vector((sx * 0.004, -0.012, 0.05)), q + Vector((sx * 0.02, -0.004, 0.1)), q + Vector((sx * 0.035, 0.035 + h.rng.random() * 0.02, 0.105 + h.rng.random() * 0.025)), 10))
        h.follow(strands("kalgi", lst, 0.00045, mats.cloth("#ded8c8", 0.6)), "head")
        for drop, lift in ((0.0, 0.62), (0.012, 0.45)):
            pts = [pos(i % NA, lift - drop * 3 * math.sin(i / NA * math.pi * 2) ** 2, 0.012) for i in range(0, NA + 1, 2)]
            for q in pts:
                h.follow(sphere("pl", q, 0.0036, mats.pearl()), "head")
    band = [pos(i % NA, 0.035, 0.008) for i in range(NA)]
    edge = tube("rimband", band, 0.0042, gold if style == "mughal" else mats.cloth(accent or "#d9a441", 0.6), cyclic=True)
    h.follow(edge, "head")
    if style != "mughal":
        # loose tail (chhoga) falling behind the neck
        verts, faces = [], []
        start = pos(NA // 2 - 7, 0.3, 0.004)
        for j in range(30):
            t = j / 29
            c = start + Vector((0.02 * t + 0.01 * math.sin(t * 5), 0.055 * math.sin(t * math.pi * 0.6), -0.36 * t))
            w = 0.035 + 0.04 * t
            for q in range(9):
                u = q / 8 - 0.5
                verts.append(c + Vector((u * w, 0.008 * math.sin(u * 16 + t * 4), 0)))
        for j in range(29):
            for q in range(8):
                a = j * 9 + q
                faces.append([a, a + 1, a + 10, a + 9])
        tail = _obj(h.name + "_tail", verts, faces, cloth)
        so = tail.modifiers.new("solid", "SOLIDIFY")
        so.thickness = 0.0015
        h.follow(tail, "head")
    return parts
