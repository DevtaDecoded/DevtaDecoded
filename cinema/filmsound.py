"""Score and effects for the Ramprasad film, ducked under the voice-over.
  python filmsound.py voiceover.mp3 outdir     -> mix.wav, voice.wav, bed.wav
Music: original composition played through the FluidR3 GM sample library (MIT licence) with fluidsynth.
Effects: synthesised here."""
import os, struct, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
# effect generators are shared with the first reel (everything above its score section)
exec(open(os.path.join(HERE, "reelsound.py")).read().split("# ---------------- score")[0])
out = sys.argv[2]
os.makedirs(out, exist_ok=True)

# ================================================================ music as MIDI
TPS = 960                                  # ticks per second (120 bpm, 480 per beat)
NAMES = {"C": 0, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}


def n(s):
    return 12 * (int(s[-1]) + 1) + NAMES[s[:-1]]


# channel: (program, volume, pan, reverb)
INST = {"str": (48, 88, 64, 90), "trem": (44, 80, 50, 90), "spic": (45, 95, 72, 60), "cello": (42, 100, 54, 85), "bass": (43, 105, 64, 60),
        "horn": (60, 108, 44, 100), "brass": (61, 92, 80, 90), "choir": (52, 84, 64, 110), "flute": (73, 96, 70, 100), "shanai": (111, 70, 60, 100),
        "sitar": (104, 92, 46, 80), "harp": (46, 92, 82, 95), "timp": (47, 110, 58, 85), "taiko": (116, 118, 64, 75), "bell": (14, 80, 70, 110)}
CH = {name: (i if i < 9 else i + 1) for i, name in enumerate(INST)}
EV = []


def note(inst, at, pitch, dur, vel=80):
    p = n(pitch) if isinstance(pitch, str) else pitch
    EV.append((int(at * TPS), 1, bytes([0x90 | CH[inst], p, int(min(127, max(1, vel)))])))
    EV.append((int((at + dur) * TPS), 0, bytes([0x80 | CH[inst], p, 0])))


def drum(at, key, vel=90):
    EV.append((int(at * TPS), 1, bytes([0x99, key, int(min(127, vel))])))
    EV.append((int((at + 0.4) * TPS), 0, bytes([0x89, key, 0])))


def chord(inst, at, pitches, dur, vel=70):
    for p in pitches.split():
        note(inst, at, p, dur, vel)


def swell(inst, a, b, lo, hi):
    for k in range(24):
        t = a + (b - a) * k / 23
        EV.append((int(t * TPS), 0, bytes([0xB0 | CH[inst], 11, int(lo + (hi - lo) * k / 23)])))
    EV.append((int((b + 0.05) * TPS), 0, bytes([0xB0 | CH[inst], 11, 127])))


def melody(inst, notes, vel=84):
    for at, p, d in notes:
        note(inst, at, p, d, vel)


def hit(at, vel=115):
    note("taiko", at, "D2", 1.4, vel)
    note("timp", at, "D2", 2.0, vel - 5)
    drum(at, 36, vel)
    drum(at, 49, vel - 30)


def war(a, b, beat=0.2, vel=96, roots=("D2",)):
    """Driving taiko and short string figure."""
    i = 0
    t = a
    while t < b - 0.05:
        s = i % 8
        if s in (0, 3, 6):
            note("taiko", t, "D2", 0.35, vel + (12 if s == 0 else 0))
        if s in (4,):
            drum(t, 41, vel)
        if s in (2, 5, 7):
            drum(t, 45, vel - 34)
        r = n(roots[(i // 16) % len(roots)])
        note("spic", t, r + 12 + (0, 0, 7, 0, 3, 0, 7, 5)[s], beat * 0.8, 72 + (16 if s == 0 else 0))
        if s == 0:
            note("bass", t, r, beat * 6, 92)
        t += beat
        i += 1


# 0 - 2.7  Chetak rears
hit(0.0, 125)
chord("str", 0.0, "D2 A2 D3 F3", 2.8, 74)
melody("horn", [(0.15, "D3", 0.45), (0.65, "A3", 0.45), (1.15, "D4", 1.5)], 108)
melody("horn", [(1.15, "A3", 1.5)], 80)
for k in range(8):
    drum(1.9 + k * 0.1, 41, 45 + k * 8)
# 2.7 - 6.15  the other hero: low pulse growing towards him
chord("cello", 2.7, "D2 A2", 3.45, 72)
swell("cello", 2.7, 6.1, 60, 127)
for k, t in enumerate(np.arange(2.8, 6.0, 0.62)):
    note("taiko", t, "D2", 0.4, 58 + k * 9)
    note("taiko", t + 0.17, "D2", 0.3, 40 + k * 7)
melody("sitar", [(3.0, "D4", 0.5), (3.5, "Eb4", 0.3), (3.8, "F#4", 0.9), (4.8, "G4", 0.35), (5.15, "F#4", 0.3), (5.45, "Eb4", 0.3), (5.75, "D4", 0.5)], 78)
chord("trem", 4.6, "D3 A3", 1.55, 60)
swell("trem", 4.6, 6.1, 30, 127)
# 6.15 - 9.25  his name
hit(6.35, 122)
chord("brass", 6.35, "D3 A3 D4", 2.7, 88)
chord("choir", 6.35, "D4 F4 A4", 2.9, 90)
chord("str", 6.35, "D2 D3 F4 A4", 2.9, 80)
melody("horn", [(7.55, "D4", 0.35), (7.9, "F4", 0.35), (8.25, "A4", 0.9)], 104)
hit(7.6, 96)
# 9.25 - 15.05  like a son
for k, p in enumerate("D3 A3 D4 F4 A4 F4 D4 A3 Bb2 F3 Bb3 D4 F4 D4 Bb3 F3 G2 D3 G3 Bb3 D4 Bb3 G3 D3 A2 E3 A3 C#4".replace("C#4", "Db4").split()):
    note("harp", 9.35 + k * 0.205, p, 0.9, 66)
for a, c in ((9.25, "D3 F3 A3"), (10.95, "Bb2 D3 F3"), (12.6, "G2 D3 Bb3"), (14.2, "A2 E3 Db4")):
    chord("str", a, c, 1.75, 52)
melody("flute", [(9.5, "A4", 0.9), (10.4, "G4", 0.3), (10.7, "F4", 0.9), (11.7, "D4", 0.5), (12.3, "F4", 0.4), (12.7, "G4", 0.8), (13.5, "Bb4", 0.4),
                 (13.9, "A4", 1.1)], 82)
# 15.05 - 17.3  armies
chord("trem", 15.05, "D3 A3 D4", 2.25, 76)
swell("trem", 15.05, 17.25, 40, 127)
melody("horn", [(15.15, "D3", 0.9), (16.1, "Eb3", 0.5), (16.6, "F#3", 0.7)], 100)
chord("choir", 15.5, "D3 A3", 1.8, 66)
t = 15.1
step_ = 0.34
while t < 17.25:
    note("taiko", t, "D2", 0.3, 60 + (t - 15) * 26)
    t += step_
    step_ = max(0.07, step_ * 0.86)
# 17.3 - 21.65  the charge
hit(17.3, 127)
war(17.3, 21.6, 0.19, 100, ("D2", "D2", "Bb1", "C2"))
melody("brass", [(17.5, "D4", 0.75), (18.3, "F4", 0.35), (18.7, "E4", 0.35), (19.1, "D4", 1.1), (20.35, "A3", 0.35), (20.75, "C4", 0.35), (21.15, "D4", 0.45)], 98)
chord("choir", 17.3, "D3 A3 D4", 4.3, 70)
# 21.65 - 25.4  the Maharana rides: the theme
war(21.65, 25.35, 0.19, 84, ("D2", "Bb1"))
melody("horn", [(21.7, "D4", 0.38), (22.08, "A4", 0.75), (22.86, "G4", 0.38), (23.24, "F4", 0.38), (23.62, "G4", 0.38), (24.0, "A4", 1.3)], 116)
melody("str", [(21.7, "D5", 0.38), (22.08, "A5", 0.75), (22.86, "G5", 0.38), (23.24, "F5", 0.38), (23.62, "G5", 0.38), (24.0, "A5", 1.3)], 74)
chord("str", 21.65, "D3 F3 A3", 1.9, 70)
chord("str", 23.55, "Bb2 D3 F3", 1.85, 70)
# 25.4 - 29.4  the arrow
chord("trem", 25.4, "D3 Eb3", 1.9, 62)
swell("trem", 25.4, 27.2, 40, 120)
chord("bass", 25.4, "D2", 1.85, 80)
for t in (25.5, 26.0, 26.5):
    note("timp", t, "D2", 0.4, 70)
hit(27.25, 110)
chord("str", 27.4, "D2 A2", 2.0, 44)
melody("cello", [(27.6, "A3", 0.6), (28.2, "G3", 0.5), (28.7, "F3", 0.7)], 88)
# 29.4 - 32.3  alone, unbroken
hit(29.4, 116)
war(29.4, 32.25, 0.18, 100, ("D2",))
melody("horn", [(29.5, "D4", 0.6), (30.15, "F4", 0.6), (30.8, "A4", 0.9), (31.7, "G4", 0.55)], 112)
chord("choir", 29.4, "D4 A4", 2.9, 72)
# 32.3 - 38  two elephants
chord("bass", 32.3, "D2", 5.6, 100)
chord("trem", 32.3, "D3 Eb3 A3", 3.25, 60)
melody("brass", [(32.5, "D2", 0.9), (33.5, "Eb2", 0.9), (34.5, "D2", 1.0)], 112)
for k, t in enumerate(np.arange(32.4, 35.4, 0.62)):
    note("timp", t, "D2", 0.5, 72 + k * 8)
    note("taiko", t, "D2", 0.5, 66 + k * 8)
hit(35.55, 124)
chord("brass", 35.55, "Eb3 G3 Bb3", 1.0, 100)
hit(36.67, 124)
chord("brass", 36.67, "D3 F#3 A3", 1.3, 104)
# 38 - 46.8  the leap and the chains
ost = ["D3", "F3", "Eb3", "D3", "A3", "D3", "G3", "F3"]
t, i = 38.05, 0
while t < 41.35:
    note("spic", t, n(ost[i % 8]) + (12 if t > 39.7 else 0), 0.17, 62 + i * 2)
    if i % 4 == 0:
        note("taiko", t, "D2", 0.3, 64 + i)
    t += 0.21
    i += 1
chord("trem", 39.6, "D4 Ab4", 1.8, 70)
swell("trem", 39.6, 41.35, 40, 127)
hit(41.4, 127)
chord("choir", 41.5, "D3 F3 A3", 2.4, 76)
chord("str", 42.9, "Bb2 D3 F3", 1.9, 66)
chord("str", 44.8, "G2 Bb2 D3", 1.9, 60)
melody("cello", [(42.9, "D4", 0.9), (43.9, "C4", 0.9), (44.9, "Bb3", 0.9), (45.9, "A3", 0.9)], 92)
for t in (43.1, 43.7, 44.3, 44.9):
    note("timp", t, "D2", 0.6, 96)
    note("bell", t, "D4", 1.0, 48)
# 46.8 - 52.95  the court
chord("str", 46.9, "D2 A2", 6.0, 44)
for t in np.arange(47.0, 52.7, 0.66):
    drum(t, 64, 62)
    drum(t + 0.33, 63, 44)
    drum(t + 0.5, 63, 34)
melody("sitar", [(47.1, "D4", 0.5), (47.6, "F#4", 0.3), (47.9, "G4", 0.3), (48.2, "A4", 0.9), (49.2, "Bb4", 0.35), (49.55, "A4", 0.35), (49.9, "G4", 0.35),
                 (50.25, "F#4", 0.7), (51.05, "A4", 0.3), (51.35, "Bb4", 0.3), (51.65, "C5", 0.3), (51.95, "D5", 0.9)], 90)
chord("brass", 51.1, "D3 A3", 1.6, 58)
# 52.95 - 58.5  fruit, refusal
chord("str", 52.95, "G2 D3 Bb3", 2.9, 44)
for k, p in enumerate("G4 Bb4 D5 Bb4 G4 D4 G4 Bb4 D5 G5 D5 Bb4".split()):
    note("harp", 53.1 + k * 0.23, p, 0.8, 54)
hit(56.0, 72)
chord("cello", 56.0, "D3 A3", 2.4, 70)
melody("flute", [(56.4, "F4", 0.7), (57.1, "E4", 0.4), (57.5, "D4", 0.9)], 70)
# 58.5 - 64.6  the loyalty theme
for a, c in ((58.5, "D3 A3 F4"), (60.0, "Bb2 F3 D4"), (61.5, "F2 C4 A4"), (63.05, "C3 G3 E4")):
    chord("str", a, c, 1.65, 66)
melody("cello", [(58.6, "D3", 1.4), (60.1, "F3", 1.4), (61.6, "A3", 1.4), (63.1, "G3", 1.4)], 84)
melody("flute", [(58.8, "D4", 0.8), (59.6, "F4", 0.8), (60.4, "A4", 1.3), (61.7, "C5", 0.7), (62.4, "A4", 0.7), (63.1, "G4", 1.4)], 88)
chord("choir", 61.5, "F3 A3 C4", 3.0, 52)
# 64.6 - 71.85  hunger, and a loyalty stronger than it
chord("str", 64.7, "D2 A2", 3.3, 38)
melody("cello", [(64.9, "D3", 1.1), (66.1, "F3", 0.9), (67.0, "E3", 0.9), (67.9, "D3", 1.3)], 82)
for t in np.arange(64.8, 69.0, 1.1):
    note("timp", t, "D2", 0.3, 40)
    note("timp", t + 0.24, "D2", 0.3, 28)
chord("str", 68.1, "Bb2 F3 D4", 1.6, 62)
chord("str", 69.6, "C3 G3 E4", 2.2, 74)
swell("str", 68.1, 71.4, 60, 127)
melody("horn", [(69.4, "D4", 0.7), (70.1, "F4", 0.6), (70.7, "A4", 1.1)], 84)
# 71.85 - 78.35  the eighteenth day
for a, c in ((72.0, "D2 A2 F3"), (74.0, "G2 D3 Bb3"), (76.0, "A2 E3 Db4")):
    chord("str", a, c, 2.15, 46)
melody("shanai", [(72.2, "A4", 1.2), (73.4, "Bb4", 0.35), (73.75, "A4", 0.35), (74.1, "G4", 1.1), (75.2, "F4", 0.35), (75.55, "Eb4", 0.5),
                  (76.1, "F4", 0.5), (76.6, "E4", 0.5), (77.1, "D4", 1.3)], 70)
melody("cello", [(72.0, "D3", 2.0), (74.0, "G2", 2.0), (76.0, "A2", 2.3)], 70)
# 78.35 - 80.45  but never a slave
chord("str", 78.45, "D3 A3 D4 F#4", 2.0, 78)
chord("choir", 78.45, "D4 F#4 A4", 2.0, 88)
chord("trem", 78.45, "A3 D4", 2.0, 60)
swell("str", 78.45, 80.3, 60, 127)
swell("choir", 78.45, 80.3, 50, 127)
hit(79.55, 104)
for k in range(9):
    note("taiko", 79.7 + k * 0.08, "D2", 0.2, 50 + k * 8)
# 80.45 - end  salute
hit(80.45, 127)
war(80.45, 83.9, 0.2, 100, ("D2", "D2"))
melody("horn", [(80.55, "D4", 0.4), (80.95, "A4", 0.8), (81.8, "G4", 0.4), (82.2, "F#4", 0.4), (82.6, "A4", 0.5), (83.1, "D5", 1.7)], 118)
melody("brass", [(80.55, "D3", 1.6), (82.2, "A3", 0.9), (83.1, "D4", 1.7)], 96)
chord("choir", 80.45, "D4 F#4 A4", 4.3, 92)
chord("str", 80.45, "D2 D3 A3 F#4 D5", 4.35, 84)
hit(83.9, 127)


def write_midi(path):
    def vlq(v):
        b = [v & 127]
        while v > 127:
            v >>= 7
            b.insert(0, (v & 127) | 128)
        return bytes(b)
    ev = [(0, -1, b"\xff\x51\x03\x07\xa1\x20")]
    for name, (prog, vol, pan, rev) in INST.items():
        c = CH[name]
        ev += [(0, -1, bytes([0xC0 | c, prog])), (0, -1, bytes([0xB0 | c, 7, vol])), (0, -1, bytes([0xB0 | c, 10, pan])), (0, -1, bytes([0xB0 | c, 91, rev]))]
    ev += [(0, -1, bytes([0xB9, 7, 100])), (0, -1, bytes([0xB9, 91, 70]))]
    ev += EV + [(int((T + 0.5) * TPS), 2, b"\xff\x2f\x00")]
    ev.sort(key=lambda e: (e[0], e[1]))
    data, last = b"", 0
    for tick, _, msg in ev:
        data += vlq(tick - last) + msg
        last = tick
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(data)) + data)


write_midi(out + "/score.mid")
subprocess.run(["fluidsynth", "-ni", "-g", "0.55", "-r", str(SR), "-F", out + "/score.wav", SF2, out + "/score.mid"], check=True, capture_output=True)
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out + "/score.wav", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
score = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
score = np.pad(score, ((0, max(0, N - len(score))), (0, 0)))[:N]
score *= 0.5 / (np.percentile(np.abs(score), 99.7) + 1e-9)

# ================================================================ effects, tied to what is on screen
put(fx, 0.0, boom(), 0.45)
put(fx, 0.0, whoosh(0.9), 0.25)
for at in (1.85, 2.05, 2.16, 2.3):                      # Chetak's forefeet come down
    put(fx, at, hoof(), 0.2, -0.2)
wind(0.0, 9.0, 0.035)
put(fx, 5.6, whoosh(0.9, 1500), 0.2)
put(fx, 6.45, trumpet(1.9), 0.40)
for at in (9.9, 12.9, 14.0):                            # soft breath and cloth
    put(fx, at, whoosh(0.9, 500), 0.10)
wind(15.0, 10.4, 0.04)
put(fx, 15.3, roar(2.2), 0.09)
put(fx, 17.35, trumpet(1.4), 0.34)
put(fx, 17.3, roar(8.0), 0.13)
for i in range(13):
    put(fx, 17.45 + i * 0.33, step(1.2), 0.32, 0.2 * (-1) ** i)
for at in (18.5, 18.95, 19.45, 19.8, 20.35, 20.9, 21.2):
    put(fx, at, clang(), 0.14, rng.uniform(-0.7, 0.7))
put(fx, 19.0, whoosh(0.6), 0.22)
for i in range(22):                                     # gallop
    for off in (0, 0.07, 0.125):
        put(fx, 21.68 + i * 0.167 + off, hoof(), 0.13, -0.4 + i * 0.035)
    if i % 3 == 0:
        put(fx, 21.7 + i * 0.167, clang(), 0.025, 0.3)  # armour
for at in (25.6, 26.05):
    put(fx, at, clang(), 0.10, rng.uniform(-0.7, 0.7))
put(fx, 26.5, whoosh(0.75, 7000), 0.45, -0.5)
x = tt(0.4)
put(fx, 27.25, np.sin(2 * np.pi * 140 * x) * np.exp(-x * 22) + norm(filt(rng.standard_normal(len(x)), 200, 3000)) * np.exp(-x * 50), 0.5)
put(fx, 28.75, step(1.0), 0.4, 0.5)                     # the mahout lands
put(fx, 28.35, trumpet(1.0), 0.26)
put(fx, 29.5, trumpet(1.7), 0.38)
for i in range(8):
    put(fx, 29.45 + i * 0.36, step(1.1), 0.28)
for i in range(6):
    put(fx, 32.4 + i * 0.55, step(1.3), 0.34, -0.4 if i % 2 else 0.4)
put(fx, 33.6, trumpet(0.9), 0.14, -0.5)
put(fx, 37.0, trumpet(0.9), 0.14, 0.5)
put(fx, 39.5, whoosh(1.9, 2200), 0.30)
put(fx, 41.4, step(1.3), 0.5)
put(fx, 41.55, trumpet(1.1), 0.24)
for at, g in ((43.1, 0.3), (43.7, 0.34), (44.3, 0.4), (45.0, 0.36), (45.7, 0.3)):
    put(fx, at, chain(0.7), g, rng.uniform(-0.6, 0.6))
put(fx, 43.4, trumpet(1.3), 0.22)
for i in range(6):                                      # slow captive steps into the hall
    put(fx, 46.95 + i * 0.62, step(0.8), 0.2)
    put(fx, 47.15 + i * 0.62, chain(0.35), 0.12)
for i, f in enumerate((587.3, 440.0, 587.3)):           # fruit dishes set down
    x = tt(1.0)
    put(fx, 53.05 + i * 0.3, (np.sin(2 * np.pi * f * x) + 0.4 * np.sin(2 * np.pi * f * 2.76 * x)) * np.exp(-x * 5), 0.05, -0.3 + i * 0.3)
put(fx, 56.35, chain(0.4), 0.08)
put(fx, 56.5, whoosh(0.9, 450), 0.14)
put(fx, 61.5, whoosh(1.4, 1800), 0.12)
wind(64.6, 7.2, 0.035)
for k in range(28):                                     # night insects
    x = tt(0.09)
    put(fx, 64.8 + k * 0.25, np.sin(2 * np.pi * 4300 * x) * np.sin(2 * np.pi * 55 * x) ** 2, 0.016, 0.7 if k % 3 else -0.6)
put(fx, 69.3, whoosh(1.4, 1800), 0.12)
wind(71.9, 6.4, 0.035)
put(fx, 78.4, whoosh(1.2, 2000), 0.2)
put(fx, 80.45, trumpet(1.9), 0.30)
put(fx, 83.9, boom(), 0.5)


# ================================================================ mix under the voice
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
speaking = np.convolve(speaking, np.ones(hop * 18) / (hop * 18), "same")
bed = score * (1 - 0.52 * speaking)[:, None] * 0.62 + fx * (1 - 0.35 * speaking)[:, None] * 0.52
bed = np.tanh(bed * 1.1) / 1.1
bed *= env(T, 0.03, 0.6)[:, None]
vs = np.stack([voice, voice], 1)
mix = vs + bed
peak = np.abs(mix).max()
if peak > 0.97:
    mix = np.tanh(mix * 0.95) / 0.95
save(out + "/voice.wav", vs)
save(out + "/bed.wav", bed)
save(out + "/mix.wav", mix)
