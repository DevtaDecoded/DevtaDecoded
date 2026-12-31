"""The three principals: distinct face morphs, costume layers and accessories. One definition, reused by every shot."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import mats
from human import Human, SKEL, _obj, bez, face_hair, sphere, strands, tube, turban

M = "macrodetails/"


def _sym(name):
    return ["%s/l-%s" % (name.split("/")[0], name.split("/")[1]), "%s/r-%s" % (name.split("/")[0], name.split("/")[1])]


def _targets(macro, face, pairs=()):
    t = dict(macro)
    t.update(face)
    for name, w in pairs:
        for n in _sym(name):
            t[n] = w
    return t


SPECS = {
    "pratap": {
        "name": "pratap", "seed": 3, "height": 1.84, "skin": "#a2714d", "stubble": 0.45,
        "targets": _targets(
            {M + "caucasian-male-young": 0.55, M + "asian-male-young": 0.2, M + "african-male-young": 0.25,
             M + "universal-male-young-maxmuscle-averageweight": 0.85},
            {"chin/chin-prominent-incr": 0.5, "chin/chin-width-incr": 0.55, "chin/chin-bones-incr": 0.6,
             "nose/nose-hump-incr": 0.55, "nose/nose-scale-depth-incr": 0.35, "nose/nose-scale-vert-incr": 0.2,
             "head/head-square": 0.35, "forehead/forehead-scale-vert-incr": 0.2, "eyebrows/eyebrows-trans-down": 0.5,
             "mouth/mouth-scale-horiz-incr": 0.2},
            [("cheek/cheek-bones-incr", 0.6), ("eyes/eye-height2-decr", 0.15)]),
    },
    "akbar": {
        "name": "akbar", "seed": 11, "height": 1.70, "skin": "#b4835c", "stubble": 0.2,
        "targets": _targets(
            {M + "caucasian-male-young": 0.4, M + "asian-male-young": 0.45, M + "african-male-young": 0.15,
             M + "universal-male-young-averagemuscle-maxweight": 0.35, M + "universal-male-young-averagemuscle-averageweight": 0.4},
            {"head/head-round": 0.55, "head/head-fat-incr": 0.2, "nose/nose-width2-incr": 0.3, "nose/nose-point-down": 0.3,
             "mouth/mouth-lowerlip-volume-incr": 0.25, "chin/chin-width-incr": 0.2},
            [("cheek/cheek-volume-incr", 0.35), ("eyes/eye-epicanthus-in", 0.35), ("eyes/eye-height2-decr", 0.35)]),
    },
    "mansingh": {
        "name": "mansingh", "seed": 29, "height": 1.73, "skin": "#9a6b48", "stubble": 0.6,
        "targets": _targets(
            {M + "caucasian-male-young": 0.3, M + "caucasian-male-old": 0.25, M + "asian-male-young": 0.15, M + "african-male-young": 0.3,
             M + "universal-male-young-maxmuscle-maxweight": 0.3, M + "universal-male-young-averagemuscle-averageweight": 0.4},
            {"head/head-rectangular": 0.4, "head/head-age-incr": 0.5, "nose/nose-width1-incr": 0.45, "nose/nose-flaring-incr": 0.35,
             "nose/nose-scale-depth-incr": 0.15, "mouth/mouth-upperlip-volume-decr": 0.4, "chin/chin-height-incr": 0.25},
            [("eyes/eye-bag-incr", 0.55), ("cheek/cheek-bones-incr", 0.25)]),
    },
}


class Marks:
    def __init__(self, h):
        j = lambda b: h.joint(SKEL["bones"][b]["head"])
        self.hip = j("upperleg01.L").z
        self.knee = j("lowerleg01.L").z
        self.ankle = j("foot.L").z
        self.shoulder = j("upperarm01.L").z
        self.neck = j("neck01").z
        self.waist = self.hip + (self.shoulder - self.hip) * 0.27
        self.elbow = j("lowerarm01.L")
        self.wrist = j("wrist.L")


TORSO = ("spine", "clavicle", "shoulder", "breast", "pelvis", "root")
ARMS = ("upperarm", "lowerarm")
LEGS = ("upperleg", "lowerleg", "pelvis", "root", "spine05")


def skirt(h, mk, mat, hem_z, flare, name="skirt", trim=None, pleats=26, open_front=0.0):
    NA, NV = 128, 18
    top = mk.waist + 0.02
    centre_y = h.joint(SKEL["bones"]["spine05"]["head"]).y
    radius = []
    for i in range(NA):
        a = 2 * math.pi * i / NA
        d = Vector((math.sin(a), -math.cos(a), 0))
        p = h.radial(Vector((0, centre_y, top - 0.02)), d)
        r = (Vector((p.x, p.y, 0)) - Vector((0, centre_y, 0))).length
        radius.append(min(r, 0.2))
    for _ in range(6):
        radius = [(radius[i - 1] + radius[i] + radius[(i + 1) % NA]) / 3 for i in range(NA)]
    verts, faces, weights = [], [], []
    for j in range(NV + 1):
        t = j / NV
        z = top + (hem_z - top) * t
        for i in range(NA):
            a = 2 * math.pi * i / NA
            d = Vector((math.sin(a), -math.cos(a), 0))
            r = radius[i] + 0.024 + flare * t ** 0.85
            r += 0.018 * t ** 0.6 * (abs(math.sin(a * pleats / 2 + math.sin(a * 3) * 1.4)) - 0.6) + 0.006 * t * math.sin(a * 7 + 2)
            v = Vector((0, centre_y, z)) + d * r
            verts.append(v)
            leg = min(1.0, max(0.0, (t - 0.1) / 0.8))
            side = min(1.0, max(0.0, (v.x + 0.08) / 0.16))
            weights.append((leg, side))
    for j in range(NV):
        for i in range(NA):
            a, b = j * NA + i, j * NA + (i + 1) % NA
            faces.append([a, a + NA, b + NA, b])
    o = _obj(h.name + "_" + name, verts, faces, mat)

    def bind(ob, w):
        groups = {n: ob.vertex_groups.new(name=n) for n in ("root", "upperleg01.L", "upperleg01.R")}
        for i, (leg, side) in enumerate(w):
            groups["root"].add([i], 1 - leg, "REPLACE")
            groups["upperleg01.L"].add([i], leg * side, "REPLACE")
            groups["upperleg01.R"].add([i], leg * (1 - side), "REPLACE")
        m = ob.modifiers.new("arm", "ARMATURE")
        m.object = h.rig
        ob.parent = h.rig

    bind(o, weights)
    so = o.modifiers.new("solid", "SOLIDIFY")
    so.thickness = 0.003
    s = o.modifiers.new("sub", "SUBSURF")
    s.render_levels = 1
    if trim:
        for row, height in ((NV - 1, 1), (NV - 2, 1)):
            vs = verts[row * NA:(row + 2) * NA]
            out = []
            for k, v in enumerate(vs):
                d = Vector((v.x, v.y - centre_y, 0)).normalized()
                out.append(v + d * 0.0045)
            fs = [[i, i + NA, (i + 1) % NA + NA, (i + 1) % NA] for i in range(NA)]
            if row == NV - 1:
                b = _obj(h.name + "_" + name + "_hem", out, fs, trim)
                bind(b, weights[row * NA:(row + 2) * NA])
    return o


def diagonal_closure(h, mk, mat, r=0.0045):
    pts = []
    for i in range(16):
        t = i / 15
        x = 0.045 - 0.14 * t
        z = mk.neck - 0.02 - (mk.neck - 0.02 - mk.waist - 0.03) * t
        pts.append(h.front(x, z, 0.0165))
    o = tube("closure", pts, r, mat)
    h.follow(o, "spine02")


def necklace(h, mk, drop, mat_bead, r_bead, n=60, pendant=None):
    cy = h.joint(SKEL["bones"]["neck01"]["head"]).y
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        s = math.sin(a)
        front = max(0.0, math.cos(a))
        x = 0.075 * s
        z = mk.neck - 0.012 - drop * front ** 1.6
        if math.cos(a) > 0.05:
            p = h.front(x, z, 0.024)
        else:
            p = h.radial(Vector((0, cy, mk.neck - 0.005)), Vector((s, -math.cos(a), 0)), 0.014)
        pts.append(p)
    for p in pts:
        h.follow(sphere("bead", p, r_bead, mat_bead, 10, 6), "spine01")
    if pendant:
        p = h.front(0, mk.neck - 0.012 - drop, 0.03)
        h.follow(sphere("pendant", p + Vector((0, 0, -0.018)), 0.017, mats.metal("#d8a640", 0.22, 160.0), scale=(1, 0.35, 1.25)), "spine01")
        h.follow(sphere("pstone", p + Vector((0, -0.007, -0.018)), 0.009, mats.gem(pendant), scale=(1, 0.6, 1.25)), "spine01")


def sash(h, mk, color, stripe):
    cl = mats.cloth(color, 0.75, 800.0, stripe, "stripe")
    for k, (dz, off) in enumerate(((0.028, 0.027), (-0.012, 0.031), (-0.046, 0.026))):
        h.shell("sash%d" % k, lambda i, v, n, dz=dz: h.is_part(i, *TORSO, "upperleg") and abs(v.z - (mk.waist + dz)) < 0.035, off, cl, thickness=0.004, wrinkle=0.004)
    # hanging patka ends
    for sx, length in ((0.035, 0.42), (-0.03, 0.36)):
        verts, faces = [], []
        for j in range(16):
            t = j / 15
            z = mk.waist - 0.03 - length * t
            base = h.front(sx, max(z, mk.hip - 0.02), 0.045)
            y = base.y - 0.05 * t
            for q in range(9):
                u = q / 8 - 0.5
                verts.append(Vector((sx + u * (0.06 + 0.03 * t), y + 0.006 * math.sin(u * 18), z)))
        for j in range(15):
            for q in range(8):
                a = j * 9 + q
                faces.append([a, a + 9, a + 10, a + 1])
        o = _obj(h.name + "_patka", verts, faces, cl)
        so = o.modifiers.new("solid", "SOLIDIFY")
        so.thickness = 0.003
        h.follow(o, "root")
        band = [verts[15 * 9 + q] + Vector((0, -0.004, 0.012)) for q in range(9)]
        h.follow(tube("fringe", band, 0.006, mats.metal("#c99a36", 0.35, 0.0)), "root")


def shoes(h, mk, mat):
    """Closed leather mojari: a padded hull around each foot, with an upturned toe."""
    for sg, side in ((1, "L"), (-1, "R")):
        pts = [h.V[i] for i in h.used if h.V[i].x * sg > 0 and h.V[i].z < mk.ankle + 0.005]
        cen = sum(pts, Vector()) / len(pts)
        bm = bmesh.new()
        for p in pts:
            d = p - cen
            q = p + d.normalized() * 0.009
            q.z = max(q.z, 0.002)
            bm.verts.new(q)
        tip = min(pts, key=lambda p: p.y)
        bm.verts.new((tip.x, tip.y - 0.035, tip.z + 0.035))
        res = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=list(set(res.get("geom_interior", []) + res.get("geom_unused", []))), context="VERTS")
        me = bpy.data.meshes.new("shoe")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(h.name + "_shoe" + side, me)
        bpy.context.scene.collection.objects.link(o)
        me.materials.append(mat)
        r = o.modifiers.new("remesh", "REMESH")
        r.mode = "VOXEL"
        r.voxel_size = 0.006
        r.use_smooth_shade = True
        sm = o.modifiers.new("smooth", "SMOOTH")
        sm.iterations = 6
        sm.factor = 0.6
        h.follow(o, "foot." + side)


def base_clothes(h, mk, coat, trim, pants, boots, sleeve_offset=0.01):
    h.shell("pants", lambda i, v, n: h.is_part(i, *LEGS) and mk.ankle + 0.02 < v.z < mk.waist + 0.02, 0.006, mats.cloth(pants, 0.85), wrinkle=0.002)
    h.shell("boots", lambda i, v, n: h.is_part(i, "foot", "lowerleg") and mk.ankle - 0.02 < v.z < mk.ankle + 0.09, 0.01, mats.leather(boots), thickness=0.003, trim=mats.metal("#b98a30", 0.4, 0.0), trim_r=0.003)
    shoes(h, mk, mats.leather(boots))
    wrist_x = abs(mk.wrist.x)

    def upper(i, v, n):
        if h.is_part(i, *ARMS, "wrist"):
            return abs(v.x) < wrist_x - 0.008
        return (h.is_part(i, *TORSO, "neck01", "upperleg")) and mk.waist - 0.06 < v.z < mk.neck + 0.012

    h.shell("jama", upper, sleeve_offset, coat, wrinkle=0.0028, trim=trim, trim_r=0.0042)


def armour(h, mk, plate_mat, rim_mat, mail=True, pauldrons=True, stud=True):
    if mail:
        h.shell("mail", lambda i, v, n: (h.is_part(i, *TORSO) or (h.is_part(i, "upperarm") and abs(v.x) < abs(mk.elbow.x) - 0.045)) and mk.waist - 0.02 < v.z < mk.neck - 0.012, 0.016, mats.chainmail(), trim=rim_mat, trim_r=0.0035)
    lo, hi = mk.waist + 0.055, mk.shoulder - 0.02
    cz = (lo + hi) / 2 + 0.02

    def front(i, v, n):
        if not h.is_part(i, *TORSO) or n.y > -0.45 or not (lo < v.z < hi + 0.02):
            return False
        return abs(v.x) < 0.125 - max(0.0, v.z - cz) * 0.45

    h.shell("plate_front", front, 0.027, plate_mat, thickness=0.006, sub=2, trim=rim_mat, trim_r=0.0055)
    h.shell("plate_back", lambda i, v, n: h.is_part(i, *TORSO) and n.y > 0.55 and lo < v.z < hi and abs(v.x) < 0.13, 0.027, plate_mat, thickness=0.006, trim=rim_mat, trim_r=0.005)
    h.shell("plate_side", lambda i, v, n: h.is_part(i, *TORSO) and abs(n.x) > 0.72 and lo < v.z < hi - 0.09, 0.025, plate_mat, thickness=0.005, trim=rim_mat, trim_r=0.0045)
    # central boss (char-aina mirror) and corner studs
    if stud:
        c = h.front(0, cz - 0.02, 0.036)
        h.follow(sphere("boss", c, 0.042, rim_mat, 32, 16, (1, 0.22, 1)), "spine02")
        h.follow(sphere("boss2", c + Vector((0, -0.008, 0)), 0.018, plate_mat, 24, 12, (1, 0.5, 1)), "spine02")
        for k in range(12):
            a = k / 12 * math.pi * 2
            h.follow(sphere("s", h.front(math.cos(a) * 0.06, cz - 0.02 + math.sin(a) * 0.06, 0.035), 0.0055, rim_mat, 8, 6), "spine02")
    if pauldrons:
        for s in (1, -1):
            sh = h.joint(SKEL["bones"]["upperarm01." + ("L" if s > 0 else "R")]["head"])
            h.shell("pauldron%d" % s, lambda i, v, n, sh=sh, s=s: v.x * s > 0 and (v - sh).length < 0.105 and h.is_part(i, "upperarm", "shoulder", "clavicle") and n.z > -0.1, 0.03, plate_mat, thickness=0.005, sub=2, trim=rim_mat, trim_r=0.0045)
    # dastana (vambraces)
    for s in (1, -1):
        e = Vector((mk.elbow.x * s, mk.elbow.y, mk.elbow.z))
        w = Vector((mk.wrist.x * s, mk.wrist.y, mk.wrist.z))
        ax = w - e
        h.shell("dastana%d" % s, lambda i, v, n, e=e, ax=ax, s=s: v.x * s > 0 and h.is_part(i, "lowerarm") and 0.3 < (v - e).dot(ax) / ax.length_squared < 0.96, 0.017, plate_mat, thickness=0.004, trim=rim_mat, trim_r=0.004)


# ------------------------------------------------------------------ weapons (built along +Z from the grip at origin)
def _group(name, parts):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    for p in parts:
        p.parent = e
    return e


def talwar(sheathed=False):
    gold = mats.metal("#d2a143", 0.28, 140.0)
    steel = mats.metal("#c9ccd0", 0.16, 0.0, 0.8)
    parts = [tube("grip", [(0, 0, -0.05), (0, 0, 0.045)], 0.014, mats.leather("#3a1d12")),
             sphere("pommel", (0, 0, -0.062), 0.03, gold, scale=(1, 1, 0.35)),
             tube("guard", [(-0.055, 0, 0.052), (0, 0, 0.05), (0.055, 0, 0.052)], 0.008, gold),
             tube("knuckle", [(0.05, 0, 0.05), (0.052, 0, -0.01), (0.012, 0, -0.064)], 0.005, gold)]
    pts = [(0.09 * (i / 14) ** 2.2, 0, 0.055 + 0.74 * i / 14) for i in range(15)]
    if sheathed:
        parts.append(tube("scabbard", pts, 0.021, mats.cloth("#5a0f16", 0.6), [1.0] * 13 + [0.75, 0.3]))
        for i in (1, 7, 13):
            parts.append(tube("band", [pts[i], pts[i + 1]], 0.025, gold, [1, 1]))
    else:
        verts, faces = [], []
        for i, p in enumerate(pts):
            w = 0.022 * (1 - (i / 14) ** 5) + 0.001
            verts += [Vector((p[0] - w, 0, p[2])), Vector((p[0], -0.0035, p[2])), Vector((p[0] + w, 0, p[2])), Vector((p[0], 0.0035, p[2]))]
        for i in range(14):
            for k in range(4):
                faces.append([i * 4 + k, i * 4 + (k + 1) % 4, i * 4 + 4 + (k + 1) % 4, i * 4 + 4 + k])
        parts.append(_obj("blade", verts, faces, steel, smooth=False))
    return _group("talwar", parts)


def spear(below=1.05, above=1.25):
    gold = mats.metal("#d2a143", 0.3, 100.0)
    steel = mats.metal("#c2c6cb", 0.2, 0.0, 0.75)
    parts = [tube("shaft", [(0, 0, -below), (0, 0, above)], 0.0165, mats.leather("#4a2a17", 0.4)),
             tube("socket", [(0, 0, above - 0.02), (0, 0, above + 0.08)], 0.022, gold, [1, 0.75]),
             tube("head", [(0, 0, above + 0.08), (0, 0, above + 0.14), (0, 0, above + 0.33)], 0.03, steel, [0.45, 1.0, 0.04]),
             tube("butt", [(0, 0, -below), (0, 0, -below + 0.09)], 0.02, gold)]
    for z in (-0.09, 0.09):
        parts.append(tube("ring", [(0, 0, z - 0.008), (0, 0, z + 0.008)], 0.021, gold))
    return _group("spear", parts)


def dhal(radius=0.27):
    """Domed round shield facing +Y local, with rim, bosses and painted field."""
    NA, NR = 64, 14
    verts, faces = [Vector((0, 0.085, 0))], []
    for j in range(1, NR + 1):
        t = j / NR
        for i in range(NA):
            a = 2 * math.pi * i / NA
            y = 0.085 * math.cos(t * math.pi / 2) ** 0.8 + (0.012 if j == NR else 0)
            verts.append(Vector((radius * t * math.cos(a), y, radius * t * math.sin(a))))
    for i in range(NA):
        faces.append([0, 1 + i, 1 + (i + 1) % NA])
    for j in range(NR - 1):
        for i in range(NA):
            a, b = 1 + j * NA + i, 1 + j * NA + (i + 1) % NA
            faces.append([a, a + NA, b + NA, b])
    face = _obj("dhal", verts, faces, mats.leather("#2b130c", 0.28))
    so = face.modifiers.new("solid", "SOLIDIFY")
    so.thickness = 0.008
    gold = mats.metal("#d2a143", 0.28, 120.0)
    parts = [face]
    for rr, th in ((radius, 0.011), (radius * 0.68, 0.0045)):
        y = 0.085 * math.cos(rr / radius * math.pi / 2) ** 0.8 + 0.012
        parts.append(tube("rim", [(rr * math.cos(k / 64 * 2 * math.pi), y if rr < radius else 0.012, rr * math.sin(k / 64 * 2 * math.pi)) for k in range(64)], th, gold, cyclic=True))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        rr = radius * 0.42
        y = 0.085 * math.cos(rr / radius * math.pi / 2) ** 0.8 + 0.008
        parts.append(sphere("boss", (rr * math.cos(a), y, rr * math.sin(a)), 0.031, gold, 24, 12, (1, 0.6, 1)))
    return _group("shield", parts)


def place(obj, position, up=(0, 0, 1), face=(0, 1, 0)):
    """Orient a prop: local +Z -> `up`, local +Y as close to `face` as possible."""
    z = Vector(up).normalized()
    y = Vector(face)
    y = (y - z * y.dot(z)).normalized()
    x = y.cross(z)
    M3 = Matrix((x, y, z)).transposed()
    obj.matrix_world = Matrix.Translation(Vector(position)) @ M3.to_4x4()
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ characters
def make(who):
    mats_reset = None
    h = Human(SPECS[who])
    mk = Marks(h)
    h.mk = mk
    gold = mats.metal("#d8a640", 0.27, 110.0)
    if who == "pratap":
        coat = mats.cloth("#8e1f14", 0.8, 850.0, "#d79a2e", "buti")
        base_clothes(h, mk, coat, gold, "#d8cdb4", "#4a2413")
        steel = mats.metal("#8f9294", 0.3, 210.0, 0.55)
        armour(h, mk, steel, gold)
        skirt(h, mk, mats.cloth("#b8420f", 0.8, 800.0, "#e3a83a", "buti"), mk.knee - 0.03, 0.12, trim=gold)
        sash(h, mk, "#d96a10", "#f0c25a")
        necklace(h, mk, 0.085, mats.pearl(), 0.0052, pendant="#0f5a32")
        face_hair(h, "rajput", "#120e0c")
        turban(h, "#dc6a10", "#f2bc3e", "stripe", "rajput")
    elif who == "akbar":
        coat = mats.cloth("#6a0d1c", 0.6, 1000.0, "#d9a83a", "buti")
        base_clothes(h, mk, coat, gold, "#e6dcc4", "#7a1d24", 0.012)
        skirt(h, mk, coat, mk.ankle + 0.3, 0.17, trim=gold, pleats=34)
        diagonal_closure(h, mk, gold, 0.0065)
        sash(h, mk, "#d5a43c", "#7a1420")
        for d, r in ((0.075, 0.0062), (0.16, 0.0058), (0.265, 0.0064)):
            necklace(h, mk, d, mats.pearl(), r, 72 if d < 0.2 else 96, "#8d0f22" if d > 0.15 else None)
        for s in (1, -1):
            e = mk.elbow
            h.shell("bazuband%d" % s, lambda i, v, n, s=s: v.x * s > 0 and h.is_part(i, "upperarm") and abs(e.x) - 0.115 < abs(v.x) < abs(e.x) - 0.075, 0.019, gold, thickness=0.004)
        face_hair(h, "mughal", "#16100d")
        turban(h, "#d9c79c", "#9c1f2a", "stripe", "mughal")
    else:
        coat = mats.cloth("#1d4535", 0.75, 900.0, "#b99339", "buti")
        base_clothes(h, mk, coat, gold, "#cfc3a8", "#33190f")
        armour(h, mk, mats.metal("#8f7340", 0.32, 220.0, 0.55), gold, pauldrons=False)
        skirt(h, mk, mats.cloth("#e2d6bb", 0.8, 800.0, "#8d2a22", "buti"), mk.knee - 0.08, 0.11, trim=mats.cloth("#8d2a22", 0.7))
        sash(h, mk, "#8d2a22", "#d5a43c")
        necklace(h, mk, 0.11, mats.gem("#0d5c3a"), 0.0075, 44, "#8d0f22")
        face_hair(h, "commander", "#1c1613", grey="#3a332e")
        turban(h, "#8d2a22", "#e2d6bb", "stripe", "commander", "#0f5a32")
    return h


def stand(h, spread=0.24):
    for s, sg in (("L", 1), ("R", -1)):
        h.arm(s, (sg * spread, -0.02, -1), (sg * 0.12, -0.22, -1), (sg * 0.05, -0.2, -1))
        h.curl(s, 18)
    h.turn("upperleg01.L", (0, 1, 0), -3)
    h.turn("upperleg01.R", (0, 1, 0), 3)
