"""Render reusable library assets (transparent character cutouts + environment plates).
Each asset is rendered once and then reused by every documentary, so a character never changes.
  python library_render.py <out_library_dir>
"""
import math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector
import rig, env, shots, cast, mats

LIB = os.path.abspath(sys.argv[1])
_valley, _court, _dust, _Camera = env.valley, env.court, env.dust, rig.Camera
CAMS = []


class Cam(_Camera):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        CAMS.append(self)


class _Map:
    class _In:
        default_value = (0, 0, 0)
    inputs = {"Location": _In()}


def studio(sun_dir=(-0.6, -0.55, 0.45), ground=True, warm="#ffd2a0", energy=3.6, **_):
    sc = bpy.context.scene
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    rig.world(hdri=os.path.join(env.A, "kloofendal_noon.hdr"), strength=0.6, rot=120)
    rig.sun(sun_dir, energy, warm, 2.0)
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=40)
        bpy.context.object.is_shadow_catcher = True


def use_studio():
    env.valley = studio
    env.court = lambda: studio((-0.7, -0.6, 0.55), warm="#ffdcae", energy=3.0)
    env.dust = lambda *a, **k: (bpy.data.objects.new("nodust", None), _Map())
    shots._courtier = lambda *a, **k: None
    rig.Camera = Cam


def use_real():
    env.valley, env.court, env.dust, rig.Camera = _valley, _court, _dust, _Camera


def out(path, t0):
    final = os.path.join(LIB, path)
    os.makedirs(os.path.dirname(final), exist_ok=True)
    rig.render(final + ".tmp.png")
    os.replace(final + ".tmp.png", final)
    print("ASSET", path, round(time.time() - t0, 1), flush=True)


def done(path):
    return os.path.exists(os.path.join(LIB, path))


def shoot(builder, views, samples=28):
    """views: list of (path, width, height, u, cam_fn(update_offset) -> (pos, target, lens))"""
    todo = [v for v in views if not done(v[0])]
    if not todo:
        return
    rig.fresh(1280, 720, samples)
    CAMS.clear()
    upd = builder()
    cam = CAMS[-1]
    for path, w, h, u, fn in todo:
        t0 = time.time()
        upd(u)
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = w, h
        pos, tgt, lens, focus = fn(u)
        cam.data.dof.aperture_fstop = 5.6
        cam.look(pos, tgt, focus=focus, lens=lens)
        out(path, t0)


def view(pos, tgt, lens, focus=None):
    return lambda u: (Vector(pos), Vector(tgt), lens, Vector(focus or tgt))


def standing_views(who):
    base = "characters/%s/" % who
    return [
        (base + "full.png", 900, 1350, 0.5, view((0.9, -5.6, 1.25), (0, 0, 1.08), 72)),
        (base + "portrait.png", 1100, 1100, 0.5, view((0.55, -2.6, 1.68), (0, 0, 1.54), 90, (0, -0.1, 1.68))),
    ]


def build_standing(who):
    def b():
        if who == "maharana-pratap":
            return shots.standing()
        if who == "akbar":
            return shots.akbar()
        studio()
        h = cast.make("mansingh")
        cast.stand(h, 0.2)
        rig.area((-1.6, -2.2, 2.4), (0, 0, 1.5), 45, 1.2, "#ffe0ba")
        rig.Camera(62, 4)
        return lambda u: None
    return b


def chetak_view(u):
    y = 0.0
    return Vector((-8.4, -4.6 + y, 1.55)), Vector((0, -0.25 + y, 1.62)), 74, Vector((0, -0.3 + y, 2.2))


def elephant_view(u):
    y = 0.0
    return Vector((11.0, -13.0 + y, 2.6)), Vector((0, -0.4 + y, 2.75)), 66, Vector((0, -0.3 + y, 3.8))


def plate(path, seed, sun, pos, tgt, lens):
    if done(path):
        return
    t0 = time.time()
    rig.fresh(2112, 1188, 24)
    _valley(sun_dir=sun, seed=seed)
    cam = _Camera(lens, 8.0)
    cam.look(pos, tgt, focus=(0, -10, 0.5), lens=lens)
    out(path, t0)


def foreground(path):
    if done(path):
        return
    t0 = time.time()
    rig.fresh(2112, 1188, 24)
    studio((-0.6, -0.4, 0.4), ground=False)
    import random
    rng = random.Random(3)
    rock_mat = mats.stone("#8c6446", 2.2)
    rocks = [env._rock_mesh(s, rock_mat) for s in range(4)]
    grass = mats.simple("#b08a46", 0.8)
    for side in (-1, 1):
        for k in range(14):
            s = rng.uniform(0.18, 0.55)
            env._inst(rocks[k % 4], (side * rng.uniform(1.7, 3.4), rng.uniform(-1.0, 2.0), s * 0.1), (s, s, s * 0.8), (0, 0, rng.random() * 6))
        for g in range(40):
            cx, cy = side * rng.uniform(1.2, 3.6), rng.uniform(-1.5, 1.5)
            blades = []
            for _ in range(60):
                bx, by = rng.gauss(cx, 0.07), rng.gauss(cy, 0.07)
                ln = rng.uniform(0.2, 0.55)
                blades.append([Vector((bx, by, 0)), Vector((bx + (bx - cx), by, ln * 0.7)), Vector((bx + (bx - cx) * 2.6, by, ln))])
            env.strands("fg", blades, 0.004, grass)
    cam = _Camera(35, 2.0)
    cam.look((0, -5.5, 1.1), (0, 0, 0.9), focus=(0, -1, 0.3), lens=35)
    out(path, t0)


plate("environments/aravalli-valley/plate.png", 4, (-0.62, -0.5, 0.38), (0, 26, 7.5), (0, -40, 5.0), 30)
plate("environments/desert-plain/plate.png", 12, (0.55, -0.62, 0.3), (14, 30, 3.2), (-20, -60, 6.0), 36)
plate("environments/aerial-hills/plate.png", 21, (-0.8, -0.2, 0.3), (0, 120, 70), (0, -120, 0), 32)
foreground("environments/aravalli-valley/foreground.png")
if not done("environments/mughal-court/plate.png"):
    t0 = time.time()
    rig.fresh(2112, 1188, 32)
    _court()
    cam = _Camera(36, 5.6)
    cam.look((0, -7.4, 1.9), (0, 0.6, 1.75), lens=36)
    out("environments/mughal-court/plate.png", t0)

use_studio()
shots.TRAVEL = 0.0
for who in ("maharana-pratap", "akbar", "raja-man-singh"):
    shoot(build_standing(who), standing_views(who))
shoot(shots.mansingh, [("characters/raja-man-singh/elephant.png", 1400, 1200, 0.3, elephant_view)])
shoot(shots.chetak, [("characters/maharana-pratap/gallop_%02d.png" % k, 1300, 1100, k / (0.95 * shots.FPS * shots.SHOT_SECONDS), chetak_view) for k in range(12)], 20)
use_real()
print("LIBRARY DONE", flush=True)
