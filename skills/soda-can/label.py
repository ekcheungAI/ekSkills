"""Draw the can label: MOONPEEL, a drink that does not exist.   python label.py <fonts dir> <out dir>
Writes label.png (colour) and label_ink.png (white = see-through ink over bare metal, black = solid cream ink).
The picture wraps once round the can: 182 mm wide, 145 mm high. The front is printed twice, like a real can."""
import math, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
FD, OUT = sys.argv[1:3]; S = 24; W, H = 182 * S, 145 * S
CREAM, PLUM, DEEP = (255, 240, 214), (92, 8, 48), (206, 20, 70)
top, bot = (255, 150, 92), (255, 62, 142)
mm = lambda v: int(round(v * S)); Y = lambda z: H - mm(z)                      # z: millimetres above the table


def font(name, size, w=None):
    f = ImageFont.truetype(f"{FD}/{name}.ttf", mm(size))
    if w: f.set_variation_by_axes([w])
    return f


im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
for y in range(H):
    k = y / H; d.line((0, y, W, y), fill=tuple(round(a + (b - a) * k) for a, b in zip(top, bot)))
ink = Image.new("L", (W, H), 255); di = ImageDraw.Draw(ink)


def fruit(r):
    """A round of pink grapefruit with a bite out of it: a crescent moon."""
    q = 2 * mm(r) + 4; c = q / 2; a = Image.new("RGBA", (q, q)); p = ImageDraw.Draw(a); R = mm(r)
    p.ellipse((c - R, c - R, c + R, c + R), fill=(255, 158, 40)); p.ellipse((c - R * .95, c - R * .95, c + R * .95, c + R * .95), fill=CREAM)
    n = 11
    for i in range(n):
        m = 2 * math.pi * (i + .5) / n; h = math.pi / n - .035; pts = []
        for j in range(13): t = m - h + 2 * h * j / 12; pts.append((c + R * .84 * math.cos(t), c + R * .84 * math.sin(t)))
        pts.append((c + R * .13 * math.cos(m), c + R * .13 * math.sin(m)))
        p.polygon(pts, fill=(255, 58, 84)); p.line(pts + pts[:1], fill=(255, 58, 84), width=mm(1.0), joint="curve")
        for j in range(7):
            t = m + h * .55 * math.sin(j * 2.4 + i); s = R * (.36 + .06 * j)
            p.line((c + s * math.cos(t), c + s * math.sin(t), c + (s + R * .10) * math.cos(t), c + (s + R * .10) * math.sin(t)), fill=(255, 132, 132), width=mm(.55))
    bite = Image.new("L", (q, q), 255); b = ImageDraw.Draw(bite); k = R * .80; ox, oy = R * .46, -R * .30
    b.ellipse((c + ox - k, c + oy - k, c + ox + k, c + oy + k), fill=0); rim = Image.new("L", (q, q)); b = ImageDraw.Draw(rim)
    b.ellipse((c + ox - k * 1.06, c + oy - k * 1.06, c + ox + k * 1.06, c + oy + k * 1.06), fill=255)
    a.paste(CREAM + (255,), (0, 0), Image.composite(rim, Image.new("L", (q, q)), a.getchannel("A"))); r_, g, b_, al = a.split()
    return Image.merge("RGBA", (r_, g, b_, Image.composite(al, Image.new("L", (q, q)), bite)))


def word(x, z, t, f, fill=CREAM, solid=True, edge=0.0, sp=0.0):
    """Centred text; sp adds letter space in mm."""
    w = sum(d.textlength(c, font=f) + mm(sp) for c in t) - mm(sp); x0 = x - w / 2
    for c in t:
        if edge: d.text((x0, Y(z)), c, font=f, fill=PLUM, anchor="lm", stroke_width=mm(edge), stroke_fill=PLUM)
        x0 += d.textlength(c, font=f) + mm(sp)
    x0 = x - w / 2
    for c in t:
        d.text((x0, Y(z)), c, font=f, fill=fill, anchor="lm")
        if solid: di.text((x0, Y(z)), c, font=f, fill=0, anchor="lm")
        x0 += d.textlength(c, font=f) + mm(sp)


def fitted(t, name, width):
    s = 10.0
    while d.textlength(t, font=font(name, s)) < mm(width): s += .25
    return font(name, s)


for u in (.25, .75):
    x = W * u; f = fruit(25); im.paste(f, (int(x - f.width / 2 - mm(1)), Y(91) - f.height // 2), f); ink.paste(0, (int(x - f.width / 2 - mm(1)), Y(91) - f.height // 2), f.getchannel("A"))
    for dx, z, r in ((9, 99, 2.3), (15.5, 91, 1.3), (6.5, 90, 1.0), (13.5, 105, .9)):
        for g, c in ((d, CREAM), (di, 0)): g.ellipse((x + mm(dx - r), Y(z + r), x + mm(dx + r), Y(z - r)), fill=c)
    word(x, 56.5, "MOON", fitted("MOON", "Chango-Regular", 49), edge=.9); word(x, 41.5, "PEEL", fitted("PEEL", "Chango-Regular", 49), edge=.9)
    word(x, 26.5, "PINK GRAPEFRUIT SODA", font("Manrope", 3.7, 800), sp=.28); word(x, 19.5, "330 ml", font("Manrope", 3.2, 700), sp=.1)
for u in (0, .5, 1):                                                          # small print between the two fronts
    x = W * u; f = font("Manrope", 2.6, 700)
    for i, t in enumerate(("THIS DRINK", "DOES NOT EXIST", "", "Water, bubbles,", "pink grapefruit,", "one long night", "in Blender.", "", "Best before:", "you try to open it")): word(x, 100 - i * 4, t, f)
for z, h in ((131.5, 1.2), (12.5, 1.2)):                                         # bare metal lines
    d.rectangle((0, Y(z + h), W, Y(z)), fill=(236, 236, 238))
os.makedirs(OUT, exist_ok=True); im.save(f"{OUT}/label.png"); ink.save(f"{OUT}/label_ink.png")
