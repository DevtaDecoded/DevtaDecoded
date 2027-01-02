"""Edit the film: rendered frames + dust, grade, transitions and memory dissolves, then encode.
  python filmpost.py <framesdir> <audio> <out.mp4>
  python filmpost.py <framesdir> --stills 1.0,8.0 <outdir>"""
import json, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from filmplan import FPS as RFPS, SHOTS, frames_of

W, H, FPS, DUR = 1080, 1920, 30, 84.93
ORDER = [(n, a, b) for n, (a, b) in SHOTS.items() if n != "mem"]
# per-shot look: multiply top, multiply bottom, saturation, shadow lift, dust colour
GRADE = {"dawn": ((0.90, 0.92, 1.08), (1.08, 1.00, 0.90), 1.08, 0.86, (0.95, 0.72, 0.46)),
         "battle": ((0.90, 0.90, 0.98), (1.08, 0.99, 0.86), 1.04, 0.85, (0.88, 0.66, 0.40)),
         "dusk": ((0.92, 0.84, 1.02), (1.10, 0.94, 0.84), 1.08, 0.82, (0.80, 0.46, 0.28)),
         "court": ((0.98, 0.95, 0.96), (1.03, 0.99, 0.92), 1.02, 0.96, (0.90, 0.70, 0.40)),
         "night": ((0.82, 0.92, 1.18), (0.92, 1.00, 1.18), 0.88, 0.84, (0.45, 0.55, 0.85)),
         "memory": ((1.12, 0.98, 0.80), (1.14, 0.98, 0.76), 0.78, 0.78, (0.95, 0.70, 0.40))}
MOOD = {"a": "dawn", "b": "dawn", "c": "battle", "d": "battle", "e": "battle", "f": "battle", "g": "battle", "h": "battle",
        "i": "court", "j": "court", "k": "court", "l": "night", "m": "night", "n": "dawn"}
MOOD_SHOT = {"g02": "dusk", "h02": "dusk"}
SHAKE = [(0.0, 0.45, 12), (6.5, 0.6, 12), (27.25, 0.5, 22), (28.75, 0.35, 10), (35.55, 0.45, 18), (36.67, 0.45, 18), (41.4, 0.5, 20), (80.45, 0.5, 14)]
FLASH = [0.0, 17.3, 27.25, 35.55, 36.67, 41.4]
# time, half width, kind: "x" dissolve, "k" dip to black, "w" dip to warm light
JOINS = [(9.25, 0.30, "x"), (15.05, 0.20, "k"), (46.8, 0.40, "k"), (58.5, 0.30, "x"), (64.6, 0.45, "k"), (71.85, 0.45, "k"), (76.0, 0.35, "x"), (80.45, 0.40, "w")]
# start, end, strength: the memory of Mewar rising over the picture
MEMORY = [(61.5, 64.4, 0.80), (69.3, 71.7, 0.85), (78.4, 80.45, 0.80)]

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.46 * np.clip((((xx - W / 2) / (W * 0.70)) ** 2 + ((yy - H * 0.50) / (H * 0.60)) ** 2) - 0.18, 0, 1))[..., None]
VERT = np.clip((yy / H - 0.15) / 0.55, 0, 1)[..., None]
FR = None
CACHE = {}


def cached(key, make):
    if key not in CACHE:
        if len(CACHE) > 24:
            CACHE.clear()
        CACHE[key] = make()
    return CACHE[key]


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def source(shot, fi):
    fi = min(frames_of(shot) - 1, max(0, fi))

    def make():
        im = Image.open(os.path.join(FR, shot, "f_%04d.png" % fi)).convert("RGB")
        return im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)
    dust = json.load(open(os.path.join(FR, shot, "f_%04d.json" % fi)))["dust"]
    return cached("%s%d" % (shot, fi), make), dust


def blobs():
    def make():
        out = []
        for s in range(6):
            r = np.random.default_rng(100 + s)
            n = np.asarray(Image.fromarray((r.random((12, 12)) * 255).astype(np.uint8)).resize((128, 128), Image.BICUBIC), np.float32) / 255
            y, x = np.mgrid[-1:1:128j, -1:1:128j].astype(np.float32)
            d = np.sqrt(x * x + y * y)
            a = np.clip(1 - d, 0, 1) ** 1.4 * np.clip(0.35 + 1.3 * n, 0, 1.3)
            out.append(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)))
        return out
    return cached("blobs", make)


def dust_layer(img, puffs, col):
    if not puffs:
        return img
    acc = Image.new("F", (W // 4, H // 4), 0.0)
    cover = np.zeros((H // 4, W // 4), np.float32)
    for x, y, px, a, v in puffs:
        r = int(min(900, px) / 4)
        if r < 2:
            continue
        b = np.asarray(blobs()[v].resize((r * 2, r * 2), Image.BILINEAR), np.float32) / 255 * a
        cx, cy = int(x * W / 4), int(y * H / 4)
        x0, x1, y0, y1 = max(0, cx - r), min(W // 4, cx + r), max(0, cy - r), min(H // 4, cy + r)
        if x1 <= x0 or y1 <= y0:
            continue
        part = b[y0 - cy + r:y1 - cy + r, x0 - cx + r:x1 - cx + r]
        cover[y0:y1, x0:x1] = cover[y0:y1, x0:x1] + part * (1 - cover[y0:y1, x0:x1])
    m = np.asarray(Image.fromarray((np.clip(cover, 0, 0.8) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)[..., None] / 255
    return img * (1 - m) + np.array(col, np.float32) * m


def particles(img, t, col, n, speed, size, alpha, seed):
    r = np.random.default_rng(seed)
    for px0, py0, s, v, ph in r.random((n, 5)):
        rad = size[0] + s * (size[1] - size[0])
        x = (px0 * W + speed[0] * t * (0.4 + v) + 18 * math.sin(t * 1.7 + ph * 6)) % W
        y = (py0 * H + speed[1] * t * (0.4 + v)) % H
        k = int(rad * 2.2) + 1
        x0, x1, y0, y1 = int(max(0, x - k)), int(min(W, x + k + 1)), int(max(0, y - k)), int(min(H, y + k + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        dot = np.exp(-((xx[y0:y1, x0:x1] - x) ** 2 + (yy[y0:y1, x0:x1] - y) ** 2) / (rad * rad))
        img[y0:y1, x0:x1] += dot[..., None] * np.array(col, np.float32) * (alpha * (0.6 + 0.4 * math.sin(t * 4 + ph * 9)))


def grade(im, mood):
    top, bot, sat, gamma, _ = GRADE[mood]
    img = np.asarray(im, np.float32) / 255
    img = np.power(img, gamma)                                   # open the shadows
    img = img * (np.array(top, np.float32) * (1 - VERT) + np.array(bot, np.float32) * VERT)
    img = img + 0.28 * (img * img * (3 - 2 * img) - img)
    lum = (img @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    return np.clip(lum + (img - lum) * sat, 0, 1)


def moving(shot, t):
    """The shot's picture at time t, with a slow 30 fps push that keeps the 15 fps action fluid."""
    t0, t1 = SHOTS[shot]
    lt = t - t0
    im, dust = source(shot, int(lt * RFPS + 1e-6))
    u = min(1.0, max(0.0, lt / (t1 - t0)))
    z = 1.012 + 0.022 * u + 0.05 * (1 - ease(lt / 0.2))
    sx = sy = 0.0
    for at, d, amp in SHAKE:
        if at <= t < at + d:
            k = amp * (1 - (t - at) / d)
            sx += k * math.sin(t * 71)
            sy += k * math.sin(t * 93 + 1)
    w, h = W / z, H / z
    x0 = min(max((W - w) / 2 + sx, 0), W - w)
    y0 = min(max((H - h) * 0.6 + sy, 0), H - h)
    return im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h)), dust


def picture(shot, t):
    mood = MOOD_SHOT.get(shot, MOOD[shot[0]])
    im, dust = moving(shot, t)
    img = grade(im, mood)
    return dust_layer(img, dust, GRADE[mood][4]), mood


def frame(i):
    t = i / FPS
    k = next((n for n, (_, a, b) in enumerate(ORDER) if a <= t < b), len(ORDER) - 1)
    name, t0, t1 = ORDER[k]
    img, mood = picture(name, t)
    for at, half, kind in JOINS:
        if kind == "x" and abs(t - at) < half:
            other = next((n for n, a, b in ORDER if abs((b if t >= at else a) - at) < 1e-6), None)
            if other and other != name:
                o = picture(other, at - 1e-3 if t >= at else at)[0]
                mine = 0.5 + 0.5 * ease(abs(t - at) / half)
                img = img * mine + o * (1 - mine)

    for a, b, amt in MEMORY:
        if a <= t < b:
            al = amt * ease((t - a) / 0.9) * (1 if b >= 80 else ease((b - t) / 0.5))
            u = (t - a) / (b - a)
            m, _ = source("mem", int(u * (frames_of("mem") - 1)))
            z = 1.04 + 0.06 * u
            m = m.resize((W, H), Image.BICUBIC, box=((W - W / z) / 2, (H - H / z) * 0.55, (W + W / z) / 2, (H - H / z) * 0.55 + H / z))
            mg = grade(m, "memory")
            soft = np.asarray(Image.fromarray((mg * 255).astype(np.uint8)).resize((W // 6, H // 6)).filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BILINEAR), np.float32) / 255
            mg = 1 - (1 - mg) * (1 - soft * 0.38)
            r = np.clip((((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H * 0.55) / (H * 0.44)) ** 2), 0, 1)[..., None]
            mg = mg * (1 - r * 0.5) + soft * r * 0.5
            img = img * (1 - al) + mg * al

    # bloom, drifting motes, vignette
    small = Image.fromarray((np.clip((img - 0.66) / 0.34, 0, 1) * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    bloom = np.asarray(small.filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR), np.float32) / 255
    img = 1 - (1 - np.clip(img, 0, 1)) * (1 - bloom * 0.45)
    particles(img, t, GRADE[mood][4], 60 if mood in ("battle", "dusk") else 22, (70 if mood == "battle" else 12, -14), (1.2, 4.2), 0.26, 5)
    img = np.clip(img, 0, 1) * VIG
    for at in FLASH:
        if at <= t < at + 0.28:
            img = img + (1 - img) * (0.7 * (1 - (t - at) / 0.28) ** 2) * np.array([1.0, 0.9, 0.72], np.float32)
    for at, half, kind in JOINS:
        if kind != "x" and abs(t - at) < half:
            a = 1 - ease(abs(t - at) / half)
            col = np.zeros(3, np.float32) if kind == "k" else np.array([1.0, 0.86, 0.62], np.float32)
            a = a if kind == "k" else a * 0.85
            img = img * (1 - a) + col * a
    g = np.random.default_rng(i).normal(0, 0.007, (H, W)).astype(np.float32)[..., None]
    img = np.clip(img + g, 0, 1)
    if t > DUR - 0.5:
        img = img * max(0.0, (DUR - t) / 0.5)
    return (img * 255 + 0.5).astype(np.uint8)


def init(fr):
    global FR
    FR = fr


def main():
    fr = sys.argv[1]
    init(fr)
    if sys.argv[2] == "--stills":
        os.makedirs(sys.argv[4], exist_ok=True)
        for s in sys.argv[3].split(","):
            Image.fromarray(frame(int(float(s) * FPS))).save("%s/t%s.jpg" % (sys.argv[4], s), quality=90)
        return
    missing = ["%s/%d" % (n, i) for n in SHOTS for i in range(frames_of(n))
               if not os.path.exists(os.path.join(fr, n, "f_%04d.png" % i)) or not os.path.exists(os.path.join(fr, n, "f_%04d.json" % i))]
    if missing:
        sys.exit("missing %d rendered frames, first: %s" % (len(missing), missing[:10]))
    n = int(round(DUR * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                            "-i", sys.argv[2], "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "16M",
                            "-bufsize", "32M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", "%.3f" % (n / FPS),
                            "-movflags", "+faststart", sys.argv[3]], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), init, (fr,)) as pool:
        for k in range(0, n, 180):
            for buf in pool.map(frame, range(k, min(n, k + 180)), chunksize=6):
                enc.stdin.write(buf.tobytes())
            print("encoded", min(n, k + 180), "of", n, flush=True)
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")


if __name__ == "__main__":
    main()
