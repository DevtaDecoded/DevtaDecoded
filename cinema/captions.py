"""Draw every caption and title once (Pillow with raqm). Run locally; the PNGs are committed.
  python captions.py <folder with noto-sans-devanagari .woff files> <outdir>"""
import json, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

F, OUT = sys.argv[1], sys.argv[2]
W = 1080
PHRASES = [
    (0.00, 2.70, "आपने वीर चेतक की कहानी तो सुन ली।"),
    (2.80, 5.90, "यह कहानी है हल्दीघाटी के दूसरे वीर योद्धा की,"),
    (6.24, 7.40, "जिसका नाम था"),
    (7.60, 9.10, "रामप्रसाद।"),
    (9.36, 11.99, "मेवाड़ के हाथियों का सरदार महाराणा प्रताप"),
    (12.23, 14.90, "उसे अपने बेटे की तरह प्यार करते थे।"),
    (15.18, 17.05, "हल्दीघाटी का युद्ध शुरू होते ही"),
    (17.42, 19.35, "वह मुगलों पर कहर बनकर टूटा"),
    (19.62, 21.03, "और उनकी कतारें चीर दी।"),
    (21.81, 24.85, "उसी रास्ते से महाराणा प्रताप मानसिंह की तरफ बढ़े।"),
    (25.56, 29.11, "घंटों की लड़ाई में एक तीर ने उसके महावत को गिरा दिया।"),
    (29.55, 31.75, "पर रामप्रसाद अकेला लड़ता रहा।"),
    (32.46, 35.17, "उसे रोकने के लिए मुगलों के दो हाथी आगे आए"),
    (35.55, 36.44, "गजराज"),
    (36.67, 37.60, "और रणमदार।"),
    (38.13, 42.69, "रणमदार से सरदार हुसैन खां कूदकर रामप्रसाद की पीठ पर चढ़ गया"),
    (42.99, 46.16, "और सैनिकों ने चारों ओर से उस पर जंजीरें डाल दी।"),
    (46.94, 50.35, "रामप्रसाद को बंदी बनाकर अकबर के सामने लाया गया।"),
    (51.10, 52.53, "अकबर बहुत खुश था।"),
    (53.11, 55.30, "उसके आगे तरह तरह के फल रखे गए।"),
    (56.01, 58.02, "पर रामप्रसाद ने सब ठुकरा दिया।"),
    (58.65, 61.16, "क्योंकि अकबर के लिए जो एक जंगी हाथी था"),
    (61.44, 63.98, "वह मेवाड़ का वफादार योद्धा था।"),
    (64.73, 65.76, "पेट में भूख थी"),
    (66.10, 69.37, "पर खून में बहती मेवाड़ की वफादारी उससे"),
    (69.60, 71.16, "कई गुना ज्यादा मजबूत थी।"),
    (72.01, 75.81, "कहते हैं 18वें दिन अपने महाराणा से बिछड़ने के दुख में"),
    (76.08, 77.93, "उस वीर ने दम तोड़ दिया"),
    (78.52, 79.90, "पर गुलामी नहीं की।"),
    (80.60, 82.38, "comment में"),
    (82.64, 84.80, "जय रामप्रसाद, जय महाराणा प्रताप जरूर लिखें।"),
]


def font(script, size, weight=800):
    return ImageFont.truetype("%s/noto-sans-devanagari-%s-%d-normal.woff" % (F, script, weight), size)


def runs(word):
    out = []
    for ch in word:
        s = "devanagari" if "\u0900" <= ch <= "\u097f" else "latin"
        if out and out[-1][0] == s:
            out[-1][1] += ch
        else:
            out.append([s, ch])
    return out


def width(d, word, size):
    return sum(d.textlength(txt, font=font(s, size)) for s, txt in runs(word))


def draw_lines(words, size, colors, height, line_gap):
    ink = Image.new("RGBA", (W, height))
    d = ImageDraw.Draw(ink)
    space = size * 0.28
    lines, cur = [], []
    for i, w in enumerate(words):
        if cur and sum(width(d, words[j], size) + space for j in cur) + width(d, w, size) > 900:
            lines.append(cur)
            cur = []
        cur.append(i)
    lines.append(cur)
    y = (height - len(lines) * line_gap) / 2 + line_gap * 0.72
    for ln in lines:
        x = (W - sum(width(d, words[j], size) for j in ln) - space * (len(ln) - 1)) / 2
        for j in ln:
            for s, txt in runs(words[j]):
                f = font(s, size)
                d.text((x, y), txt, font=f, fill=colors[j], anchor="ls", stroke_width=max(3, size // 13), stroke_fill=(14, 8, 4, 255))
                x += d.textlength(txt, font=f)
            x += space
        y += line_gap
    shadow = Image.new("RGBA", ink.size, (0, 0, 0, 0))
    shadow.putalpha(ink.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda a: int(a * 0.8)))
    return Image.alpha_composite(shadow, ink)


WHITE, GOLD = (255, 255, 255, 255), (255, 205, 60, 255)
cues, n = [], 0
for t0, t1, text in PHRASES:
    words = text.split()
    chunks = []
    i = 0
    while i < len(words):
        left = len(words) - i
        k = left if left <= 4 else (3 if left in (5, 6) else 4)
        chunks.append(words[i:i + k])
        i += k
    weight = [len(w) + 2 for w in words]
    at = t0
    for ch in chunks:
        for j, w in enumerate(ch):
            dur = (t1 - t0) * (len(w) + 2) / sum(weight)
            im = draw_lines(ch, 70, [GOLD if k == j else WHITE for k in range(len(ch))], 300, 100)
            im.save("%s/c%03d.png" % (OUT, n), optimize=True)
            # the last word of a chunk stays up through the short pause that follows
            cues.append([round(at, 2), round(at + dur, 2), "c%03d.png" % n])
            at += dur
            n += 1
for a, b in zip(cues, cues[1:]):
    if b[0] - a[1] < 0.45:
        a[1] = b[0]


def title(name, rows):
    im = Image.new("RGBA", (W, 420))
    y = 0
    for text, size, col in rows:
        h = int(size * 1.6)
        im.alpha_composite(draw_lines(text.split(), size, [col] * len(text.split()), h + 30, h), (0, y))
        y += h
    im.crop((0, 0, W, min(420, y + 40))).save("%s/%s.png" % (OUT, name), optimize=True)


title("t_name", [("रामप्रसाद", 150, GOLD), ("मेवाड़ का वीर हाथी", 54, WHITE)])
title("t_haldi", [("हल्दीघाटी", 118, GOLD), ("1576", 80, WHITE)])
title("t_gaj", [("गजराज", 92, GOLD)])
title("t_ran", [("रणमदार", 92, GOLD)])
title("t_day", [("18वाँ दिन", 110, GOLD)])
title("t_end", [("जय रामप्रसाद", 104, GOLD), ("जय महाराणा प्रताप", 82, WHITE), ("comment में ज़रूर लिखें", 50, (255, 170, 70, 255))])
title("t_label", [("कलात्मक चित्रण", 30, (255, 255, 255, 200))])
json.dump(cues, open(OUT + "/cues.json", "w"))
print(len(cues), "caption frames")
