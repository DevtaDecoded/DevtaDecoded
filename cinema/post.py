"""Grade the rendered frames (sun glow, bloom, colour, dust, grain, title) and encode them with the sound.
  python post.py <framesdir> <sound.wav> <out.mp4>
  python post.py <framesdir> --still <frame number> <out.png>
"""
import glob, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 24
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIGNETTE = (1 - 0.34 * np.clip((((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.66)) ** 2) - 0.25, 0, 1))[..., None]
GRADE_Y = np.clip((yy / H - 0.55) / 0.45, 0, 1)[..., None]


def rgba(name):
    a = np.asarray(Image.open(os.path.join(HERE, name)).convert("RGBA"), np.float32) / 255
    return a[..., :3], a[..., 3:]


TITLE, LABEL = rgba("title.png"), rgba("label.png")


def noise_tile(seed, cell):
    r = np.random.default_rng(seed).random((H // cell + 2, W * 2 // cell + 2)).astype(np.float32)
    im = Image.fromarray((r * 255).astype(np.uint8)).resize((W * 2, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(cell / 4))
    a = np.asarray(im, np.float32) / 255
    return np.concatenate([a, a], axis=1)


HAZE = [noise_tile(1, 160), noise_tile(2, 70)]
rng = np.random.default_rng(7)
MOTES = [(rng.random() * W, rng.random() * H, rng.uniform(1.2, 4.2), rng.uniform(8, 38), rng.uniform(-14, 4), rng.random() * 6.3) for _ in range(230)]


def screen(a, b):
    return 1 - (1 - a) * (1 - np.clip(b, 0, 1))


def grade(img, i, n, sun):
    t = i / FPS
    # warm light spilling from the sun
    if sun:
        sx, sy = sun[0] * W, (1 - sun[1]) * H
        d2 = (xx - sx) ** 2 + (yy - sy) ** 2
        glow = 0.34 * np.exp(-d2 / 190.0 ** 2) + 0.17 * np.exp(-d2 / 720.0 ** 2)
        glow *= 1 + 0.04 * np.sin(t * 2.1)
        img = screen(img, glow[..., None] * np.array([1.0, 0.66, 0.3], np.float32))
    # bloom around highlights
    small = Image.fromarray((np.clip((img - 0.66) / 0.34, 0, 1) * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    bloom = np.asarray(small.filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR), np.float32) / 255
    img = screen(img, bloom * 0.45)
    # film curve and split toning: blue shadows, gold highlights
    img = img + 0.16 * (img * img * (3 - 2 * img) - img)
    lum = (img @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    img = lum + (img - lum) * 1.1
    img = img + (1 - lum) ** 2 * np.array([-0.012, 0.004, 0.036], np.float32) + lum ** 2 * np.array([0.045, 0.012, -0.045], np.float32)
    # drifting ground dust
    off = int(t * 55) % W
    off2 = int(t * 130) % W
    haze = np.clip(HAZE[0][:, off:off + W] * 0.65 + HAZE[1][:, off2:off2 + W] * 0.35 - 0.34, 0, 1)[..., None]
    img = screen(img, haze * GRADE_Y * np.array([0.62, 0.43, 0.24], np.float32) * 0.75)
    # floating motes catching the light
    for x, y, r, vx, vy, ph in MOTES:
        px, py = int((x + vx * t + 8 * np.sin(t * 1.3 + ph)) % W), int((y + vy * t) % H)
        k = int(r * 2) + 1
        x0, x1, y0, y1 = max(0, px - k), min(W, px + k + 1), max(0, py - k), min(H, py + k + 1)
        dot = np.exp(-((xx[y0:y1, x0:x1] - px) ** 2 + (yy[y0:y1, x0:x1] - py) ** 2) / (r * r))
        tw = 0.16 + 0.12 * np.sin(t * 3 + ph)
        img[y0:y1, x0:x1] += dot[..., None] * np.array([1.0, 0.78, 0.45], np.float32) * tw
    img = np.clip(img, 0, 1) * VIGNETTE
    for (rgb, a), k in ((LABEL, 1.0), (TITLE, min(1.0, max(0.0, (t - 3.3) / 0.9)))):
        if k > 0:
            img = img * (1 - a * k) + rgb * (a * k)
    g = np.random.default_rng(i).normal(0, 0.011, (H, W)).astype(np.float32)[..., None]
    fade = min(1.0, t / 0.7) * min(1.0, (n - 1 - i) / FPS / 0.45)
    return (np.clip(img + g, 0, 1) * fade * 255 + 0.5).astype(np.uint8)


def load(path):
    img = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255
    side = path[:-4] + ".sun"
    sun = tuple(map(float, open(side).read().split())) if os.path.exists(side) else None
    return img, sun


def main():
    d = sys.argv[1]
    files = sorted(glob.glob(os.path.join(d, "f[0-9][0-9][0-9][0-9].png")))
    if sys.argv[2] == "--still":
        i = int(sys.argv[3])
        img, sun = load(os.path.join(d, "f%04d.png" % i))
        Image.fromarray(grade(img, i, 144, sun)).save(sys.argv[4])
        return
    n = 144
    if len(files) != n:
        sys.exit("expected %d frames, found %d" % (n, len(files)))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                            "-i", sys.argv[2], "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", "%.3f" % (n / FPS),
                            "-movflags", "+faststart", sys.argv[3]], stdin=subprocess.PIPE)
    for i, f in enumerate(files):
        img, sun = load(f)
        enc.stdin.write(grade(img, i, n, sun).tobytes())
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")


main()
