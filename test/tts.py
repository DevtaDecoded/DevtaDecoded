# Test voiceover only (voice licence is non-commercial: never publish it). Saves true sentence start times.
import sys, json, wave, numpy as np
from piper import PiperVoice, SynthesisConfig
voice = PiperVoice.load("/home/claude/assets_dl/tts/vits-piper-hi_IN-pratham-medium/hi_IN-pratham-medium.onnx")
lines = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
rng = np.random.default_rng(int(sys.argv[3]))
out, starts, t, sr = [], [], 0.0, 22050
def gap(s):
    global t
    out.append((rng.normal(0, 0.0004, int(s * sr))).astype(np.float32)); t += int(s * sr) / sr
gap(0.3)
for line in lines:
    ch = list(voice.synthesize(line, syn_config=SynthesisConfig(length_scale=1.08)))
    x = np.concatenate([c.audio_float_array for c in ch]); sr = ch[0].sample_rate
    loud = np.where(np.abs(x) > 0.015)[0]; x = x[loud[0]:loud[-1] + 1]
    starts.append(t); out.append(x); t += len(x) / sr
    gap(float(rng.uniform(0.38, 0.8)))
y = (np.clip(np.concatenate(out), -1, 1) * 32000).astype(np.int16)
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())
json.dump(starts, open(sys.argv[2] + ".truth.json", "w"))
print(len(lines), "lines", round(len(y) / sr, 1), "s")
