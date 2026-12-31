"""The four character-test shots. build(name, ...) creates the scene and returns update(u), u in 0..1."""
import math

import bpy
from mathutils import Matrix, Vector

import animals
import cast
import env
import mats
import rig
from human import Human, sphere, tube, turban, face_hair

FPS = 24
SHOT_SECONDS = 1.25
TRAVEL = 1.0  # 0 renders gallop/walk in place (used for looping library cutouts)
ORDER = ["standing", "chetak", "akbar", "mansingh"]


def L(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def _grip(h, side):
    w = h.world("wrist." + side)
    k = h.world("finger3-1." + side)
    return w.lerp(k, 0.85) + Vector((0, -0.028, -0.012))


def _arm_pratap(h, standing=True):
    """Spear in the right hand, dhal and sheathed talwar."""
    g = _grip(h, "R")
    sp = cast.spear(below=max(0.3, g.z - 0.02) if standing else 0.9, above=1.15 if standing else 1.45)
    cast.place(sp, g, up=(0.0, -0.02, 1) if standing else (0.03, -0.16, 1), face=(0, -1, 0))
    h.follow(sp, "wrist.R")
    tw = cast.talwar(sheathed=True)
    hip = h.world("upperleg01.L")
    cast.place(tw, hip + Vector((0.14, -0.03, 0.12)), up=(0.18, 0.62, -0.76), face=(1, 0, 0))
    h.follow(tw, "root")
    sh = cast.dhal(0.25)
    if standing:
        e, w = h.world("lowerarm01.L"), h.world("wrist.L")
        cast.place(sh, e.lerp(w, 0.55) + Vector((0.075, -0.02, 0)), up=(0, -0.1, 1), face=(1, -0.55, 0.05))
        h.follow(sh, "lowerarm01.L")
    else:
        back = h.world("spine02")
        cast.place(sh, back + Vector((0.02, 0.2, 0.02)), up=(0.1, 0, 1), face=(0.1, 1, 0.05))
        h.follow(sh, "spine02")


def standing():
    env.valley(sun_dir=(-0.62, -0.5, 0.38))
    h = cast.make("pratap")
    for s, sg in (("L", 1), ("R", -1)):
        h.turn("upperleg01." + s, (0, 1, 0), -4.5 * sg)
    h.arm("R", (-0.42, -0.1, -1), (-0.12, -0.75, -0.3), (-0.05, -1, -0.1))
    h.arm("L", (0.32, 0.05, -1), (0.06, -0.42, -0.9), (0.02, -0.4, -0.9))
    h.curl("R", 62)
    h.curl("L", 45)
    h.turn("neck02", (0, 0, 1), -7)
    _arm_pratap(h, True)
    rig.area((-1.6, -2.2, 2.4), (0, 0, 1.5), 45, 1.2, "#ffe0ba")
    rig.area((1.8, 1.4, 2.6), (0, 0, 1.6), 70, 0.6, "#ffb060")
    cam = rig.Camera(62, 2.2)
    head = h.world("head") + Vector((0, -0.02, 0.07))

    def update(u):
        t = rig.ease(u)
        pos = L((1.25, -3.55, 0.82), (0.62, -2.15, 1.55), t)
        tgt = L((0, 0, 1.18), (0, -0.05, 1.56), t)
        cam.look(pos, tgt, focus=head, lens=55 + 20 * t)

    return update


def chetak():
    env.valley(sun_dir=(-0.75, -0.3, 0.4), seed=7)
    a = animals.horse()
    a.rig.scale = (0.97, 0.97, 0.97)
    h = cast.make("pratap")
    for s, sg in (("L", 1), ("R", -1)):
        h.leg(s, (0.66 * sg, -0.62, -0.43), (0.0, 0.24, -1), (0.08 * sg, -1, -0.12))
    h.turn("spine04", (1, 0, 0), 9)
    h.turn("neck02", (1, 0, 0), -6)
    h.arm("L", (0.12, -0.3, -1), (-0.2, -1, -0.05), (-0.1, -1, -0.1))
    h.arm("R", (-0.38, -0.12, -1), (-0.1, -0.85, 0.12), (-0.05, -1, 0.05))
    h.curl("R", 62)
    h.curl("L", 50)
    _arm_pratap(h, False)
    hip = (h.world("upperleg01.L") + h.world("upperleg01.R")) / 2
    seat = a.seat * 0.97
    h.rig.location = (0, seat.y - hip.y, seat.z + 0.075 - hip.z)
    bpy.context.view_layer.update()
    animals.follow(h.rig, a.rig, "Spine")
    bpy.context.view_layer.update()
    lh_rest = _grip(h, "L")
    spine = a.rig.pose.bones["Spine"]
    lh_local = (a.rig.matrix_world @ spine.matrix).inverted() @ lh_rest
    muzzle_local = a.rig.data.bones["Head"].matrix_local.inverted() @ a.muzzle_rest
    reins = [tube("rein%d" % i, [(0, 0, 0)] * 12, 0.008, mats.leather("#4a1a10")) for i in range(2)]
    animals.set_action(a.rig, "Gallop")
    clouds = [env.dust((0, 0.9, 0.35), (1.5, 2.2, 0.9), 0.55, 0.0), env.dust((0.1, 2.4, 0.6), (2.4, 2.8, 1.5), 0.3, 4.0)]
    rig.area((-2.5, -3.0, 2.8), (0, 0, 2.0), 90, 1.5, "#ffe0ba")
    cam = rig.Camera(58, 2.0)
    base_scale = tuple(a.rig.location)

    def update(u):
        secs = u * SHOT_SECONDS
        frame = secs * FPS
        animals.set_time((frame * 0.95) % 12.0)
        y = -7.0 * secs * TRAVEL
        a.rig.location = (0, y, 0)
        bpy.context.view_layer.update()
        hm = a.rig.matrix_world @ a.rig.pose.bones["Head"].matrix
        muzzle = hm @ muzzle_local
        hand = a.rig.matrix_world @ a.rig.pose.bones["Spine"].matrix @ lh_local
        for i, r in enumerate(reins):
            side = Vector((0.075 if i == 0 else -0.075, 0, 0))
            p0 = muzzle + side
            for k, p in enumerate(r.data.splines[0].points):
                t = k / 11
                q = p0.lerp(hand, t) + side * math.sin(math.pi * t) * 1.6 + Vector((0, 0, -0.14 * math.sin(math.pi * t)))
                p.co = (q.x, q.y, q.z, 1)
        for i, (o, mp) in enumerate(clouds):
            o.location.y = y + (1.0 if i == 0 else 2.7)
            mp.inputs["Location"].default_value = (i * 4.0, secs * (2.4 - i), secs * 0.6)
        t = rig.ease(u)
        head = h.world("head")
        pos = L((-4.6, -3.7, 0.75), (-2.7, -3.9, 1.55), t) + Vector((0, y, 0))
        tgt = L((0, -0.35, 1.55), (0, -0.45, 2.05), t) + Vector((0, y, 0))
        cam.look(pos, tgt, focus=head, lens=50 + 14 * t)

    return update


def _courtier(seed, coat, turban_col, x, y, face_deg):
    base = dict(cast.SPECS["mansingh" if seed % 2 else "akbar"])
    base.update(name="courtier%d" % seed, seed=seed * 7, height=1.68 + 0.03 * (seed % 3), skin=["#a5764f", "#8f603f", "#b1815a"][seed % 3])
    h = Human(base)
    h.mk = cast.Marks(h)
    gold = mats.metal("#c79a45", 0.33, 26.0)
    c = mats.cloth(coat, 0.8, 800.0, "#b99339", "buti")
    cast.base_clothes(h, h.mk, c, gold, "#d8cdb4", "#3a1d12")
    cast.skirt(h, h.mk, c, h.mk.knee - 0.25, 0.12, trim=gold)
    cast.sash(h, h.mk, turban_col, "#e2d6bb")
    face_hair(h, "mughal" if seed % 2 == 0 else "commander", "#17110d")
    turban(h, turban_col, "#e2d6bb", "stripe", "commander", "#0f5a32")
    cast.stand(h, 0.2)
    h.rig.location = (x, y, 0)
    h.rig.rotation_euler = (0, 0, math.radians(face_deg))
    return h


def akbar():
    env.court()
    h = cast.make("akbar")
    h.rig.location = (0, 0, 0)
    for s, sg in (("L", 1), ("R", -1)):
        h.turn("upperleg01." + s, (0, 1, 0), -3 * sg)
    h.arm("R", (-0.34, -0.05, -1), (0.45, -0.82, -0.12), (0.7, -0.6, -0.1))
    h.arm("L", (0.3, 0.0, -1), (0.12, -0.3, -1), (0.05, -0.25, -1))
    h.curl("R", 28)
    h.curl("L", 30)
    h.turn("neck02", (0, 0, 1), 8)
    _courtier(2, "#1d3f34", "#8d2a22", -2.1, 1.3, 38)
    _courtier(3, "#24345c", "#c99a36", 2.15, 1.5, -40)
    cam = rig.Camera(60, 2.0)
    head = h.world("head") + Vector((0, -0.05, 0.07))

    def update(u):
        t = rig.ease(u)
        pos = L((-1.3, -4.6, 1.25), (-0.55, -2.35, 1.58), t)
        tgt = L((0, 0.3, 1.32), (0, 0, 1.52), t)
        cam.look(pos, tgt, focus=head, lens=50 + 28 * t)

    return update


def mansingh():
    env.valley(sun_dir=(0.55, -0.62, 0.42), seed=12)
    a = animals.elephant()
    h = cast.make("mansingh")
    for s, sg in (("L", 1), ("R", -1)):
        h.leg(s, (0.55 * sg, -1, -0.02), (-0.75 * sg, -0.25, -0.35), (-0.6 * sg, -0.6, -0.2))
    h.arm("R", (-0.36, -0.15, -1), (-0.05, -1, 0.12), (0, -1, 0.1))
    h.arm("L", (0.34, -0.1, -1), (0.0, -0.9, -0.35), (0, -1, -0.3))
    h.curl("R", 60)
    h.curl("L", 30)
    g = _grip(h, "R")
    sp = cast.spear(below=0.55, above=1.0)
    cast.place(sp, g, up=(-0.05, -0.12, 1), face=(0, -1, 0))
    h.follow(sp, "wrist.R")
    hip = (h.world("upperleg01.L") + h.world("upperleg01.R")) / 2
    h.rig.location = (0, -0.22 - hip.y, a.howdah_floor + 0.34 - hip.z)
    bpy.context.view_layer.update()
    animals.follow(h.rig, a.rig, "DEF-spine_02")
    animals.shrink_ears(a)
    animals.set_action(a.rig, "02_Walk")
    rig.area((3.5, -4.0, 5.0), (0, -0.2, 3.8), 160, 1.6, "#ffe0ba")
    cam = rig.Camera(55, 2.4)

    def update(u):
        secs = u * SHOT_SECONDS
        animals.set_time(14 + secs * 24)
        animals.shrink_ears(a)
        y = -1.3 * secs * TRAVEL
        a.rig.location = (0, y, 0)
        bpy.context.view_layer.update()
        head = h.world("head")
        t = rig.ease(u)
        pos = L((7.6, -10.5, 1.5), (3.1, -5.6, 3.7), t) + Vector((0, y, 0))
        tgt = L((0, -0.8, 2.7), (0, -0.35, 3.8), t) + Vector((0, y, 0))
        cam.look(pos, tgt, focus=head, lens=52 + 22 * t)

    return update


BUILD = {"standing": standing, "chetak": chetak, "akbar": akbar, "mansingh": mansingh}
