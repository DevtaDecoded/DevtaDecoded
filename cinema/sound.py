"""Synthesised soundtrack for the 6-second ridge shot: wind, drone, war drum, flag, horn swell.
  python sound.py out.wav"""
import sys, wave
import numpy as np

SR, T = 48000, 6.0
t = np.arange(int(SR * T)) / SR
rng = np.random.default_rng(3)


def band(x, lo, hi):
    f = np.fft.rfft(x)
    hz = np.fft.rfftfreq(len(x), 1 / SR)
    f *= (1 / (1 + (lo / np.maximum(hz, 1)) ** 4)) * (1 / (1 + (hz / hi) ** 4))
    y = np.fft.irfft(f, len(x))
    return y / (np.abs(y).max() + 1e-9)


L = np.zeros_like(t)
R = np.zeros_like(t)


def add(sig, gain, pan=0.0):
    global L, R
    L += sig * gain * (1 - pan) ** 0.5
    R += sig * gain * (1 + pan) ** 0.5


# wind, slightly different in each ear
for pan, ph in ((-0.8, 0.0), (0.8, 2.0)):
    add(band(rng.standard_normal(len(t)), 120, 750) * (0.65 + 0.35 * np.sin(t * 1.4 + ph)), 0.13, pan)
# low drone on C sharp
drone = sum(np.sin(2 * np.pi * 69.3 * k * t + k) / k ** 1.4 * (0.7 + 0.3 * np.sin(t * (0.5 + 0.23 * k))) for k in (1, 2, 3, 4, 6, 8))
add(drone * np.clip(t / 1.5, 0, 1), 0.085)
# flag snapping in the wind
flap = band(rng.standard_normal(len(t)), 250, 2600) * np.clip(np.sin(2 * np.pi * 1.2 * t) , 0, 1) ** 6
add(flap, 0.09, 0.55)


def drum(at, gain):
    x = np.clip(t - at, 0, None)
    on = (t >= at)
    body = np.sin(2 * np.pi * (48 * x + 45 * (1 - np.exp(-x * 14)) / 14)) * np.exp(-x * 3.2)
    skin = band(rng.standard_normal(len(t)), 80, 900) * np.exp(-x * 26)
    add(on * (body + 0.55 * skin), gain)


for at, g in ((0.35, 0.3), (1.55, 0.33), (2.35, 0.26), (2.75, 0.36), (3.35, 0.75), (4.55, 0.34), (4.95, 0.3)):
    drum(at, g)
# horn swell as the title appears
env = np.clip((t - 3.0) / 1.4, 0, 1) ** 1.5 * np.clip((T - t) / 0.7, 0, 1)
for f0, pan in ((138.6, -0.3), (207.65, 0.3), (277.2, 0.0)):
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5 * t)
    horn = sum(np.sin(2 * np.pi * f0 * k * np.cumsum(vib) / SR) / k ** 1.25 for k in range(1, 9))
    add(horn * env, 0.04, pan)
mix = np.stack([L, R], 1) * (np.clip(t / 0.4, 0, 1) * np.clip((T - t) / 0.45, 0, 1))[:, None]
mix = np.tanh(mix / np.abs(mix).max() * 1.4) * 0.85
w = wave.open(sys.argv[1], "wb")
w.setnchannels(2)
w.setsampwidth(2)
w.setframerate(SR)
w.writeframes((mix * 32767).astype(np.int16).tobytes())
w.close()
