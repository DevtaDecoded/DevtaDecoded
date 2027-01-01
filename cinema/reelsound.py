"""Soundtrack for the Ram Prasad reel: synthesised music and effects, ducked under the voiceover.
  python reelsound.py voiceover.mp3 outdir      -> outdir/mix.wav (and voice.wav / bed.wav for level checks)"""
import subprocess, sys, wave
import numpy as np

SR, T = 48000, 84.93
N = int(SR * T)
t = np.arange(N) / SR
rng = np.random.default_rng(11)
music = np.zeros((N, 2))
fx = np.zeros((N, 2))


def filt(x, lo=0, hi=20000):
    n = len(x) + 4096
    f = np.fft.rfft(x, n)
    hz = np.fft.rfftfreq(n, 1 / SR)
    if lo:
        f *= 1 / (1 + (lo / np.maximum(hz, 0.5)) ** 4)
    f *= 1 / (1 + (hz / hi) ** 4)
    return np.fft.irfft(f, n)[: len(x)]


def put(bus, at, sig, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= N:
        return
    sig = sig[: N - i]
    bus[i:i + len(sig), 0] += sig * gain * np.sqrt(1 - pan)
    bus[i:i + len(sig), 1] += sig * gain * np.sqrt(1 + pan)


def tt(d):
    return np.arange(int(d * SR)) / SR


def env(d, a, r):
    x = tt(d)
    return np.clip(x / a, 0, 1) * np.clip((d - x) / r, 0, 1)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


# ---------------- instruments
def drum(low=52, d=1.2):
    x = tt(d)
    body = np.sin(2 * np.pi * (low * x + low * (1 - np.exp(-x * 16)) / 16)) * np.exp(-x * 3.6)
    skin = norm(filt(rng.standard_normal(len(x)), 90, 1200)) * np.exp(-x * 24)
    return body + 0.6 * skin


def tak(d=0.18):
    x = tt(d)
    return norm(filt(rng.standard_normal(len(x)), 900, 5000)) * np.exp(-x * 38) + 0.5 * np.sin(2 * np.pi * 330 * x) * np.exp(-x * 30)


def saw(f, x, k=14):
    return sum(np.sin(2 * np.pi * f * n * x + n * n) / n for n in range(1, k))


def pad(freqs, d, a=1.2, r=1.2, bright=1500):
    x = tt(d)
    s = sum(saw(f * det, x) for f in freqs for det in (0.996, 1.004))
    return norm(filt(s, 60, bright)) * env(d, a, r)


def flute(f, d, slide=0.97):
    x = tt(d)
    fr = f * (slide + (1 - slide) * np.clip(x / 0.18, 0, 1)) * (1 + 0.007 * np.sin(2 * np.pi * 5.3 * x) * np.clip(x / 0.4, 0, 1))
    ph = 2 * np.pi * np.cumsum(fr) / SR
    s = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    s += norm(filt(rng.standard_normal(len(x)), f * 0.9, f * 2.5)) * 0.09
    return s * env(d, 0.14, 0.3) / 1.3


def horn(f, d):
    x = tt(d)
    ph = 2 * np.pi * np.cumsum(f * (1 - 0.05 * np.exp(-x * 7)) * (1 + 0.004 * np.sin(2 * np.pi * 5 * x))) / SR
    s = sum(np.sin(n * ph) / n ** 1.1 for n in range(1, 12))
    return norm(filt(s, 100, 2600)) * env(d, 0.25, 0.5)


def tanpura(at, d, root=73.4, gain=0.06):
    x = tt(d)
    s = np.zeros(len(x))
    for i, f in enumerate((root * 1.5, root * 2, root * 2, root)):
        pluck = np.zeros(len(x))
        k = i * 0.62
        while k < d:
            j = int(k * SR)
            y = x[: len(x) - j]
            pluck[j:] += sum(np.sin(2 * np.pi * f * n * y) * np.exp(-y * (0.8 + n * 0.12)) / n ** 0.9 for n in range(1, 11))
            k += 2.48
        s += pluck
    put(music, at, norm(s) * env(d, 0.8, 1.0), gain)


# ---------------- effects
def trumpet(d=1.6):
    x = tt(d)
    f = 330 + 210 * np.sin(np.pi * np.clip(x / d, 0, 1)) ** 0.6 + 14 * np.sin(2 * np.pi * 27 * x) + 25 * filt(rng.standard_normal(len(x)), 1, 40) * 8
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = sum(np.sin(n * ph + n) / n ** 0.75 for n in range(1, 16))
    s = s * (1 + 0.5 * norm(filt(rng.standard_normal(len(x)), 20, 120))) + 1.5 * norm(filt(rng.standard_normal(len(x)), 700, 3500))
    return norm(filt(s, 350, 3200)) * env(d, 0.08, 0.45)


def step(heavy=1.0):
    x = tt(0.5)
    return np.sin(2 * np.pi * (38 * x + 30 * (1 - np.exp(-x * 20)) / 20)) * np.exp(-x * 9) * heavy + norm(filt(rng.standard_normal(len(x)), 100, 700)) * np.exp(-x * 20) * 0.4


def hoof():
    x = tt(0.12)
    return norm(filt(rng.standard_normal(len(x)), 300, 2200)) * np.exp(-x * 45) + 0.6 * np.sin(2 * np.pi * 120 * x) * np.exp(-x * 40)


def clang():
    x = tt(0.9)
    f0 = rng.uniform(700, 1100)
    s = sum(np.sin(2 * np.pi * f0 * r * x + r) * np.exp(-x * (4 + r * 1.5)) for r in (1, 1.51, 2.27, 3.05, 4.4, 5.9))
    return norm(s + 3 * norm(filt(rng.standard_normal(len(x)), 2500, 9000)) * np.exp(-x * 60))


def chain(d=0.5):
    s = np.zeros(int(d * SR))
    for _ in range(int(d * 40)):
        x = tt(0.09)
        f = rng.uniform(1400, 4200)
        g = (np.sin(2 * np.pi * f * x) + 0.6 * np.sin(2 * np.pi * f * 1.47 * x)) * np.exp(-x * rng.uniform(40, 90))
        j = rng.integers(0, len(s) - len(g))
        s[j:j + len(g)] += g * rng.uniform(0.2, 1)
    return norm(s)


def whoosh(d=0.7, hi=3000):
    x = tt(d)
    return norm(filt(rng.standard_normal(len(x)), 250, hi)) * np.sin(np.pi * x / d) ** 3


def boom():
    x = tt(2.4)
    return np.sin(2 * np.pi * (34 * x + 40 * (1 - np.exp(-x * 7)) / 7)) * np.exp(-x * 1.7) + 0.5 * norm(filt(rng.standard_normal(len(x)), 40, 300)) * np.exp(-x * 5)


def roar(d):
    x = tt(d)
    s = norm(filt(rng.standard_normal(len(x)), 250, 1600))
    wob = 0.6 + 0.4 * norm(filt(rng.standard_normal(len(x)), 0, 7))
    return s * wob * env(d, 0.6, 0.8)


def wind(at, d, gain):
    for pan in (-0.7, 0.7):
        x = tt(d)
        put(fx, at, norm(filt(rng.standard_normal(len(x)), 100, 700)) * (0.7 + 0.3 * np.sin(x * 1.3 + pan * 3)) * env(d, 1.0, 1.0), gain, pan)


D2, F2, G2, A2, Bb2, C3 = 73.4, 87.3, 98.0, 110.0, 116.5, 130.8
D3, E3, F3, G3, A3, Bb3, C4, D4, E4, F4, G4, A4, C5, D5 = 146.8, 164.8, 174.6, 196.0, 220.0, 233.1, 261.6, 293.7, 329.6, 349.2, 392.0, 440.0, 523.3, 587.3

# ---------------- score
# opening hook
put(fx, 0.0, boom(), 0.55)
put(fx, 0.0, whoosh(0.9), 0.3)
put(music, 0.0, pad([D2, A2, D3], 6.4, 0.6, 1.5, 900), 0.16)
for i in range(16):
    for k, off in enumerate((0, 0.11, 0.2)):
        put(fx, 0.1 + i * 0.16 * 1.02 + off * 0.16, hoof(), 0.13 if k else 0.18, -0.2 + i * 0.025)
# the elephant approaches out of the dust
wind(2.6, 4.0, 0.05)
for i, at in enumerate((2.9, 3.6, 4.3, 5.0, 5.7)):
    put(fx, at, step(), 0.22 + i * 0.07)
put(fx, 4.9, whoosh(1.3, 1500), 0.25)
# name reveal
put(fx, 6.15, boom(), 0.8)
put(fx, 6.3, trumpet(1.9), 0.42)
put(music, 6.15, pad([D3, F3, A3, D4], 3.4, 0.1, 1.0, 2200), 0.17)
for at in (7.62, 8.1):
    put(music, at, drum(), 0.45)
# leader of Mewar's elephants
put(music, 9.25, pad([Bb2, D3, F3], 2.9, 0.4, 0.5), 0.17)
for i in range(6):
    put(music, 9.25 + i * 0.48, drum(58), 0.28 if i % 2 else 0.4)
    put(fx, 9.45 + i * 0.48, step(0.8), 0.16, 0.4 if i % 2 else -0.4)
# loved like a son: soft
tanpura(12.0, 3.4)
for at, f, d in ((12.25, A4, 0.8), (13.05, G4, 0.4), (13.45, F4, 0.9), (14.35, D4, 0.9)):
    put(music, at, flute(f, d), 0.14)
put(music, 12.1, pad([F2, C3, F3, A3], 3.2, 1.0, 0.8, 1100), 0.12)
# war begins
put(music, 15.0, horn(D3, 2.2), 0.24)
put(music, 15.25, horn(A3, 1.9), 0.17, 0.3)
put(fx, 15.05, boom(), 0.6)
wind(15.0, 2.4, 0.05)
for i in range(9):
    put(music, 15.9 + i * 0.17, drum(62, 0.6), 0.14 + i * 0.035)
# the charge
put(fx, 17.3, boom(), 0.65)
put(fx, 17.45, trumpet(1.4), 0.38)
put(fx, 17.3, roar(8.1), 0.14)
for i in range(13):
    put(fx, 17.4 + i * 0.33, step(1.2), 0.34)
for at in (18.9, 19.45, 19.8, 20.35, 20.9, 21.2):
    put(fx, at, clang(), 0.15, rng.uniform(-0.7, 0.7))
put(fx, 19.6, whoosh(0.6), 0.28)


def war_drums(a, b, beat=0.4, gain=0.34):
    k = 0
    while a + k * beat < b:
        put(music, a + k * beat, drum(), gain if k % 4 == 0 else gain * 0.62)
        if k % 2:
            put(music, a + k * beat + beat / 2, tak(), gain * 0.4)
        k += 1


war_drums(17.3, 25.3)
put(music, 17.3, pad([D3, A3, D4], 4.4, 0.2, 0.3, 2400), 0.13)
put(music, 21.65, pad([Bb2, F3, Bb3, D4], 3.8, 0.2, 0.4, 2400), 0.14)
# Pratap rides for Man Singh
for i in range(22):
    for off in (0, 0.07, 0.125):
        put(fx, 21.7 + i * 0.165 + off, hoof(), 0.12, -0.5 + i * 0.045)
put(music, 22.4, horn(F3, 1.8), 0.14)
# hours of fighting, then the arrow
put(music, 25.4, pad([D2, A2, D3], 4.1, 0.5, 0.6, 700), 0.17)
war_drums(25.4, 27.3, 0.5, 0.24)
for at in (25.6, 26.1, 26.8):
    put(fx, at, clang(), 0.11, rng.uniform(-0.7, 0.7))
put(fx, 27.35, whoosh(0.45, 7000), 0.5)
x = tt(0.4)
put(fx, 27.72, np.sin(2 * np.pi * 140 * x) * np.exp(-x * 22) + norm(filt(rng.standard_normal(len(x)), 200, 3000)) * np.exp(-x * 50), 0.5)
put(fx, 28.0, boom(), 0.4)
# fights alone
put(fx, 29.55, trumpet(1.7), 0.42)
war_drums(29.4, 32.2, 0.36, 0.32)
put(music, 29.4, pad([D3, F3, A3], 2.9, 0.15, 0.3, 2000), 0.15)
# two Mughal elephants
put(music, 32.3, pad([D2, 77.8, D3, 155.6], 3.3, 0.6, 0.3, 900), 0.2)
for i in range(5):
    put(fx, 32.4 + i * 0.62, step(1.3), 0.4)
put(fx, 35.55, boom(), 0.7)
put(music, 35.55, horn(A2, 0.9), 0.24, -0.4)
put(fx, 36.67, boom(), 0.7)
put(music, 36.67, horn(D2 * 1.5, 1.2), 0.24, 0.4)
# Husain Khan leaps across
put(music, 38.0, pad([G2, D3, G3, Bb3], 4.9, 0.8, 0.4, 1600), 0.15)
war_drums(38.1, 39.1, 0.5, 0.22)
for i in range(12):
    put(music, 39.2 + i * 0.17, tak(), 0.07 + i * 0.012)
put(fx, 39.3, whoosh(2.1, 2200), 0.32)
put(fx, 41.4, drum(46), 0.5)
put(fx, 41.5, trumpet(1.1), 0.24)
# chains
for at, g in ((43.1, 0.3), (43.8, 0.35), (44.4, 0.42), (45.1, 0.46), (45.7, 0.42)):
    put(fx, at, chain(0.7), g, rng.uniform(-0.6, 0.6))
    put(fx, at + 0.45, drum(44), 0.3)
put(music, 42.85, pad([C3, D3 * 1.06, G3], 3.9, 0.8, 0.6, 1400), 0.16)
# brought before Akbar
tanpura(46.8, 9.0, 73.4, 0.08)
for i in range(6):
    put(fx, 47.0 + i * 0.66, step(0.8), 0.22)
    put(fx, 47.2 + i * 0.66, chain(0.35), 0.13)
put(music, 46.9, pad([D2, A2, D3], 4.1, 0.8, 0.8, 800), 0.14)
for at, f, d in ((51.0, D4, 0.35), (51.35, F4, 0.35), (51.7, G4, 0.35), (52.05, A4, 0.8)):
    put(music, at, horn(f, d + 0.1), 0.1)
for i, f in enumerate((D5, A4, D5, F4 * 2, A4 * 2)):
    x = tt(1.2)
    put(fx, 53.15 + i * 0.4, (np.sin(2 * np.pi * f * x) + 0.4 * np.sin(2 * np.pi * f * 2.76 * x)) * np.exp(-x * 4), 0.07, -0.4 + i * 0.2)
# he refuses
put(fx, 56.0, boom(), 0.5)
put(music, 56.0, pad([Bb2, D3, F3], 2.6, 0.5, 0.8, 900), 0.14)
# loyalty theme
for a, chord in ((58.5, [D2, A2, F3, A3]), (61.4, [Bb2, F3, Bb3, D4]), (64.6, [D2, A2, D3]), (68.6, [G2, D3, G3, Bb3]), (72.0, [D2, A2, F3]), (75.6, [Bb2, D3, F3, A3])):
    put(music, a, pad(chord, 4.2, 1.2, 1.4, 1200), 0.15)
for at, f, d in ((58.7, D4, 0.9), (59.6, F4, 0.9), (60.5, A4, 1.5), (62.0, G4, 0.7), (62.7, F4, 0.7), (63.4, E4, 1.2)):
    put(music, at, flute(f, d), 0.13, 0.15)
# night, hunger
wind(64.6, 7.4, 0.04)
for k in range(28):
    x = tt(0.09)
    put(fx, 64.8 + k * 0.25, np.sin(2 * np.pi * 4300 * x) * np.sin(2 * np.pi * 55 * x) ** 2, 0.02, 0.7 if k % 3 else -0.6)
for k in range(8):
    put(fx, 64.75 + k * 0.92, drum(42, 0.5), 0.2)
    put(fx, 64.98 + k * 0.92, drum(40, 0.5), 0.13)
for at, f, d in ((69.7, A4, 1.0), (70.7, D5, 1.3)):
    put(music, at, flute(f, d), 0.12)
# the eighteenth day
for at, f, d in ((72.1, A4, 1.2), (73.3, G4, 0.6), (73.9, F4, 1.4), (75.4, E4, 0.6), (76.1, F4, 0.5), (76.6, E4, 0.5), (77.1, D4, 1.3)):
    put(music, at, flute(f, d), 0.17)
wind(72.0, 6.4, 0.03)
# never a slave
put(fx, 78.4, whoosh(1.2, 2000), 0.25)
put(fx, 79.6, boom(), 0.75)
put(music, 78.5, pad([D3, A3, D4, F4], 2.2, 0.9, 0.4, 2600), 0.2)
# salute
war_drums(80.45, 84.4, 0.4, 0.34)
put(music, 80.45, pad([D3, F3, A3, D4], 4.48, 0.2, 1.2, 2600), 0.17)
put(music, 82.64, horn(D4, 2.1), 0.17)
put(fx, 82.7, trumpet(1.9), 0.3)


# ---------------- mix under the voice
def read_voice(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-af", "highpass=f=70,loudnorm=I=-15:TP=-2:LRA=7", "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    return np.pad(v, (0, max(0, N - len(v))))[:N]


def save(path, x):
    w = wave.open(path, "wb")
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()


voice = read_voice(sys.argv[1])
hop = SR // 50
level = np.sqrt(np.convolve(voice ** 2, np.ones(hop * 4) / (hop * 4), "same"))
speaking = np.clip((level - 0.008) / 0.04, 0, 1)
speaking = np.convolve(speaking, np.ones(hop * 12) / (hop * 12), "same")
bed = music * (1 - 0.5 * speaking)[:, None] * 0.6 + fx * (1 - 0.35 * speaking)[:, None] * 0.55
bed = np.tanh(bed * 1.1) / 1.1
bed *= env(T, 0.05, 1.2)[:, None]
vs = np.stack([voice, voice], 1)
out = sys.argv[2]
save(out + "/voice.wav", vs)
save(out + "/bed.wav", bed)
save(out + "/mix.wav", np.tanh((vs + bed) * 0.95) / 0.95 if np.abs(vs + bed).max() > 0.98 else vs + bed)
