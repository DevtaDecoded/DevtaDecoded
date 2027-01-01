"""Edit the reel: layer background and characters with camera movement, effects, titles, captions; encode.
  python reelpost.py <framesdir> <textdir> <audio> <out.mp4>
  python reelpost.py <framesdir> <textdir> --stills 1.0,8.0 <outdir>"""
import json, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W, H, FPS, DUR = 1080, 1920, 30, 84.93
SHOTS = [("s01", 0.00, 2.70), ("s02", 2.70, 6.15), ("s03", 6.15, 9.25), ("s04", 9.25, 12.10), ("s05", 12.10, 15.05), ("s06", 15.05, 17.30),
         ("s07", 17.30, 21.65), ("s08", 21.65, 25.40), ("s09", 25.40, 29.40), ("s10", 29.40, 32.30), ("s11", 32.30, 35.40), ("s12", 35.40, 38.00),
         ("s13", 38.00, 42.85), ("s14", 42.85, 46.80), ("s15", 46.80, 50.95), ("s16", 50.95, 52.95), ("s17", 52.95, 55.85), ("s18", 55.85, 58.50),
         ("s19", 58.50, 64.60), ("s20", 64.60, 71.85), ("s21", 71.85, 78.35), ("s22", 78.35, 80.45), ("s23", 80.45, DUR)]
# zoom start, zoom end, sideways drift (fraction of width)
MOVE = {"s01": (1.16, 1.05, -0.035), "s02": (1.02, 1.17, 0), "s03": (1.20, 1.08, 0.01), "s04": (1.04, 1.15, 0.02), "s05": (1.05, 1.18, -0.02),
        "s06": (1.20, 1.06, 0), "s07": (1.03, 1.15, 0.01), "s08": (1.05, 1.13, -0.03), "s09": (1.04, 1.22, 0), "s10": (1.15, 1.06, 0.02),
        "s11": (1.02, 1.14, 0), "s12": (1.10, 1.16, 0), "s13": (1.03, 1.14, -0.015), "s14": (1.14, 1.05, 0.02), "s15": (1.04, 1.14, -0.02),
        "s16": (1.03, 1.14, 0), "s17": (1.16, 1.05, 0.02), "s18": (1.04, 1.18, -0.02), "s19": (1.02, 1.16, 0.015), "s20": (1.03, 1.17, -0.015),
        "s21": (1.16, 1.04, 0), "s22": (1.05, 1.18, 0), "s23": (1.14, 1.03, 0)}
LOOK = {"s01": "dawn", "s02": "dust", "s03": "dawn", "s04": "dawn", "s05": "warm", "s06": "dust", "s07": "dust", "s08": "dust", "s09": "dust",
        "s10": "dust", "s11": "dust", "s12": "dusk", "s13": "dust", "s14": "dust", "s15": "court", "s16": "court", "s17": "court", "s18": "court",
        "s19": "dusk", "s20": "night", "s21": "dusk", "s22": "dawn", "s23": "dawn"}
# multiply for the top of frame, for the bottom, saturation, dust / ember colour
GRADE = {"dawn": ((0.80, 0.80, 0.98), (1.10, 0.98, 0.84), 1.12, (1.0, 0.80, 0.50)),
         "warm": ((0.86, 0.80, 0.86), (1.12, 0.98, 0.82), 1.08, (1.0, 0.82, 0.55)),
         "dust": ((0.74, 0.66, 0.66), (1.08, 0.94, 0.78), 1.06, (1.0, 0.72, 0.42)),
         "dusk": ((0.62, 0.50, 0.66), (1.10, 0.86, 0.72), 1.10, (1.0, 0.46, 0.20)),
         "night": ((0.80, 0.90, 1.18), (0.90, 1.00, 1.22), 0.95, (0.55, 0.70, 1.0)),
         "court": ((0.96, 0.92, 0.94), (1.08, 1.00, 0.88), 1.05, (1.0, 0.78, 0.40))}
SHAKE = [(0.0, 0.5, 14), (6.15, 0.7, 20), (17.3, 4.3, 12), (27.72, 0.6, 22), (29.55, 0.9, 12), (35.55, 0.5, 20), (36.67, 0.5, 20),
         (41.4, 0.5, 22), (43.0, 3.2, 5), (79.6, 0.6, 18)]
FLASH = [0.0, 6.15, 17.3, 29.4, 35.55, 36.67, 41.4, 79.6]
TITLES = [("t_name.png", 6.5, 9.25, 250), ("t_haldi.png", 15.15, 17.30, 250), ("t_gaj.png", 35.55, 36.65, 240), ("t_ran.png", 36.67, 38.0, 240),
          ("t_day.png", 72.4, 76.0, 240), ("t_end.png", 82.6, DUR + 1, 190)]

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.42 * np.clip((((xx - W / 2) / (W * 0.72)) ** 2 + ((yy - H * 0.52) / (H * 0.62)) ** 2) - 0.2, 0, 1))[..., None]
VERT = np.clip((yy / H - 0.18) / 0.5, 0, 1)[..., None]
CAPSHADE = (1 - 0.38 * np.exp(-((yy - 1420) / 190.0) ** 2))[..., None]
FR, TX = None, None
CACHE = {}


def cached(key, make):
    if key not in CACHE:
        if len(CACHE) > 60:
            CACHE.clear()
        CACHE[key] = make()
    return CACHE[key]


def layer(shot, name, mode):
    def make():
        im = Image.open(os.path.join(FR, shot, name)).convert(mode)
        return im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)
    return cached(shot + name, make)


def text(name):
    return cached("t" + name, lambda: Image.open(os.path.join(TX, name)).convert("RGBA"))


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def window(z, dx, dy, ax=0.5, ay=0.7):
    """Source rectangle for a zoom anchored near the ground line, so feet stay planted."""
    w, h = W / z, H / z
    x0 = min(max((W - w) * ax + dx, 0), W - w)
    y0 = min(max((H - h) * ay + dy, 0), H - h)
    return (x0, y0, x0 + w, y0 + h)


def meta(shot):
    return cached("m" + shot, lambda: json.load(open(os.path.join(FR, shot, "meta.json"))))


def particles(img, t, col, n, speed, size, alpha, seed):
    r = np.random.default_rng(seed)
    p = r.random((n, 5))
    for px0, py0, s, v, ph in p:
        rad = size[0] + s * (size[1] - size[0])
        x = (px0 * W + speed[0] * t * (0.4 + v) + 18 * math.sin(t * 1.7 + ph * 6)) % W
        y = (py0 * H + speed[1] * t * (0.4 + v)) % H
        k = int(rad * 2.2) + 1
        x0, x1, y0, y1 = int(max(0, x - k)), int(min(W, x + k + 1)), int(max(0, y - k)), int(min(H, y + k + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        dot = np.exp(-((xx[y0:y1, x0:x1] - x) ** 2 + (yy[y0:y1, x0:x1] - y) ** 2) / (rad * rad))
        img[y0:y1, x0:x1] += dot[..., None] * np.array(col, np.float32) * (alpha * (0.6 + 0.4 * math.sin(t * 4 + ph * 9)))


def noise_tex(seed, cell):
    def make():
        r = np.random.default_rng(seed).random((H // cell + 2, W * 2 // cell + 2))
        im = Image.fromarray((r * 255).astype(np.uint8)).resize((W * 2, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(cell / 4))
        a = np.asarray(im, np.float32) / 255
        return np.concatenate([a, a], axis=1)
    return cached("n%d" % seed, make)


def over(img, rgba, x, y, k=1.0):
    a = np.asarray(rgba, np.float32) / 255
    h, w = a.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    a = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = a[..., 3:] * k
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - al) + a[..., :3] * al


def frame(i):
    t = i / FPS
    name, t0, t1 = next(s for s in SHOTS if s[1] <= t < s[2] or s is SHOTS[-1])
    lt, u = t - t0, (t - t0) / (t1 - t0)
    m = meta(name)
    z0, z1, drift = MOVE[name]
    z = z0 + (z1 - z0) * (0.75 * u + 0.25 * ease(u))
    z *= 1 + 0.09 * (1 - ease(lt / 0.22))          # punch-in on each cut
    sx = sy = 0.0
    for at, d, amp in SHAKE:
        if at <= t < at + d:
            k = amp * (1 - (t - at) / d)
            sx += k * math.sin(t * 71)
            sy += k * math.sin(t * 93 + 1)
    dx = drift * W * (u - 0.5) + sx
    # background moves less than the characters: parallax
    bg = layer(name, "bg.png", "RGB").resize((W, H), Image.BILINEAR, box=window(1 + (z - 1) * 0.72 + 0.012, dx * 0.6, sy * 0.7))
    fi = min(m["frames"] - 1, int(lt * m["fps"]))
    fg = layer(name, "fg_%03d.png" % fi, "RGBA").resize((W, H), Image.BILINEAR, box=window(z, dx, sy))
    comp = bg.convert("RGBA")
    comp.alpha_composite(fg)
    img = np.asarray(comp.convert("RGB"), np.float32) / 255

    look = LOOK[name]
    top, bot, sat, dcol = GRADE[look]
    img = img * (np.array(top, np.float32) * (1 - VERT) + np.array(bot, np.float32) * VERT)
    img = img + 0.22 * (img * img * (3 - 2 * img) - img)
    lum = (img @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    img = lum + (img - lum) * sat
    if look in ("dawn", "warm"):
        d2 = (xx - W * 0.82) ** 2 + (yy - H * 0.30) ** 2
        glow = (0.30 * np.exp(-d2 / 260.0 ** 2) + 0.16 * np.exp(-d2 / 800.0 ** 2))[..., None] * np.array([1.0, 0.66, 0.30], np.float32)
        img = 1 - (1 - np.clip(img, 0, 1)) * (1 - glow)
    small = Image.fromarray((np.clip((img - 0.68) / 0.32, 0, 1) * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    bloom = np.asarray(small.filter(ImageFilter.GaussianBlur(8)).resize((W, H), Image.BILINEAR), np.float32) / 255
    img = 1 - (1 - np.clip(img, 0, 1)) * (1 - bloom * 0.4)

    col = np.array(dcol, np.float32)
    if look in ("dust", "dawn", "dusk", "warm"):
        off = int(t * (190 if name in ("s07", "s08", "s10", "s14") else 60)) % W
        hz = np.clip(noise_tex(1, 180)[:, off:off + W] * 0.65 + noise_tex(2, 80)[:, (off * 2) % W:(off * 2) % W + W] * 0.35 - 0.36, 0, 1)
        k = 1.15 if name in ("s02", "s07", "s10", "s11", "s14") else 0.6
        img = img + (1 - img) * (hz * np.clip((yy / H - 0.52) / 0.3, 0, 1))[..., None] * col * k
    particles(img, t, dcol, 70, (60 if look == "dust" else 14, -46 if look == "dusk" else -10), (1.5, 5.0), 0.30 if look != "night" else 0.22, 5)

    if name == "s09" and m.get("track"):
        tr = m["track"][min(len(m["track"]) - 1, fi)]
        a0, a1 = 27.38, 27.74
        if a0 <= t <= a1 + 0.5:
            box = window(z, dx, sy)
            tx, ty = (tr[0] * W - box[0]) * z, (tr[1] * H - box[1]) * z
            if t > a1:
                tx, ty = cached("hit", lambda: (tx, ty))
            k = ease((t - a0) / (a1 - a0)) if t < a1 else 1.0
            hx, hy = -120 + (tx + 120) * k, ty - 380 + 380 * k
            ang = math.atan2(380, tx + 120)
            ov = Image.new("RGBA", (W, H))
            d = ImageDraw.Draw(ov)
            bx, by = hx - 190 * math.cos(ang), hy - 190 * math.sin(ang)
            d.line((bx, by, hx, hy), fill=(70, 40, 18, 255), width=7)
            for s in (-1, 1):
                d.polygon((hx + 26 * math.cos(ang), hy + 26 * math.sin(ang), hx + s * 11 * math.sin(ang), hy - s * 11 * math.cos(ang), hx, hy), fill=(190, 190, 195, 255))
                d.line((bx, by, bx - 34 * math.cos(ang) + s * 18 * math.sin(ang), by - 34 * math.sin(ang) - s * 18 * math.cos(ang)), fill=(215, 90, 30, 255), width=7)
            if t < a1:
                d.line((bx - 220 * math.cos(ang), by - 220 * math.sin(ang), bx, by), fill=(255, 235, 200, 90), width=5)
            over(img, ov, 0, 0)

    img = np.clip(img, 0, 1) * VIG
    for at in FLASH:
        if at <= t < at + 0.28:
            img = img + (1 - img) * (0.75 * (1 - (t - at) / 0.28) ** 2) * np.array([1.0, 0.9, 0.72], np.float32)
    # dips between moods
    for at, span, colr in ((64.6, 0.45, 0.0), (71.85, 0.4, 0.0), (46.8, 0.35, 0.0), (78.35, 0.55, 1.0)):
        k = max(0.0, 1 - abs(t - at) / span)
        if k:
            img = img * (1 - k) + colr * k * np.array([1.0, 0.86, 0.62], np.float32)

    g = np.random.default_rng(i).normal(0, 0.006, (H, W)).astype(np.float32)[..., None]
    img = np.clip(img + g, 0, 1)
    cue = next((c for c in cached("cues", lambda: json.load(open(os.path.join(TX, "cues.json")))) if c[0] <= t < c[1]), None)
    ending = t >= 82.6
    if cue and not ending:
        img = img * CAPSHADE
    for fn, a, b, y in TITLES:
        if a <= t < b:
            k = ease((t - a) / 0.25) * ease((b - t) / 0.2)
            im = text(fn)
            s = 1 + 0.35 * (1 - ease((t - a) / 0.25))
            if s > 1.001:
                im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
            over(img, im, (W - im.width) // 2, y - int((im.height - text(fn).height) / 2), k)
    if cue and not ending:
        im = text(cue[2])
        pop = 1 + 0.06 * (1 - ease((t - cue[0]) / 0.12))
        if pop > 1.001:
            im = im.resize((int(im.width * pop), int(im.height * pop)), Image.BILINEAR)
        over(img, im, (W - im.width) // 2, 1420 - im.height // 2)
    lab = text("t_label.png")
    over(img, lab, 0, 96)
    if t > DUR - 0.35:
        img = img * max(0.0, (DUR - t) / 0.35)
    return (img * 255 + 0.5).astype(np.uint8)


def init(fr, tx):
    global FR, TX
    FR, TX = fr, tx


def main():
    fr, tx = sys.argv[1], sys.argv[2]
    init(fr, tx)
    if sys.argv[3] == "--stills":
        os.makedirs(sys.argv[5], exist_ok=True)
        for s in sys.argv[4].split(","):
            Image.fromarray(frame(int(float(s) * FPS))).save("%s/t%s.jpg" % (sys.argv[5], s), quality=90)
        return
    missing = [n for n, _, _ in SHOTS if not os.path.exists(os.path.join(fr, n, "meta.json"))]
    if missing:
        sys.exit("missing shots: %s" % missing)
    n = int(round(DUR * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                            "-i", sys.argv[3], "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-maxrate", "8800k",
                            "-bufsize", "14M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", "%.3f" % (n / FPS),
                            "-movflags", "+faststart", sys.argv[4]], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), init, (fr, tx)) as pool:
        for k in range(0, n, 240):
            for buf in pool.map(frame, range(k, min(n, k + 240)), chunksize=8):
                enc.stdin.write(buf.tobytes())
            print("encoded", min(n, k + 240), "of", n, flush=True)
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")


if __name__ == "__main__":
    main()
