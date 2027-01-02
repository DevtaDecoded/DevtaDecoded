"""Print the render matrix: each entry is one runner's share of frames.  film/render.txt: "all" or shot names."""
import json, sys
from filmplan import SHOTS, frames_of

want = open(sys.argv[1]).read().split()
names = list(SHOTS) if want[0] == "all" else want
out = []
for n in names:
    total = frames_of(n)
    parts = -(-total // 40)
    for i in range(parts):
        a, b = total * i // parts, total * (i + 1) // parts
        out.append({"shot": n, "a": a, "b": b})
print(json.dumps(out))
