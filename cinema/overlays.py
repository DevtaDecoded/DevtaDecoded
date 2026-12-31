"""Draw the title and the 'artistic depiction' label once (needs Pillow with raqm). Outputs are committed."""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

F = sys.argv[1]  # folder holding the Noto Serif Devanagari .woff files


def font(script, weight, size):
    return ImageFont.truetype("%s/noto-serif-devanagari-%s-%d-normal.woff" % (F, script, weight), size)


def layer(draw_fn):
    ink = Image.new("RGBA", (1920, 1080))
    draw_fn(ImageDraw.Draw(ink))
    shadow = Image.new("RGBA", ink.size, (10, 6, 3, 0))
    shadow.putalpha(ink.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda a: min(255, int(a * 1.5))))
    return Image.alpha_composite(shadow, ink)


def title(d):
    d.text((104, 800), "महाराणा प्रताप", font=font("devanagari", 900, 92), fill=(247, 214, 138, 255))
    d.rectangle((108, 935, 560, 938), fill=(214, 164, 74, 255))
    d.text((106, 958), "हल्दीघाटी का युद्ध", font=font("devanagari", 700, 40), fill=(244, 236, 220, 255))
    x = 106 + d.textlength("हल्दीघाटी का युद्ध", font=font("devanagari", 700, 40)) + 24
    d.text((x, 958), "1576", font=font("latin", 700, 40), fill=(244, 236, 220, 255))


def label(d):
    d.text((1876, 34), "कलात्मक चित्रण", font=font("devanagari", 700, 26), fill=(255, 255, 255, 190), anchor="ra")


layer(title).save("title.png")
layer(label).save("label.png")
