"""YouTube thumbnail 1280x720 — NVIDIA story. Original artwork: procedural chip, typography, presenter cut-out (MODNet matte)."""
import sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720
GREEN = (118, 185, 0)
LIME = (170, 255, 60)
RED = (235, 30, 45)
WHITE = (255, 255, 255)
ASSETS = sys.argv[2]
F_AR = f'{ASSETS}/Alexandria.ttf'
F_EN = f'{ASSETS}/Anton.ttf'
rng = np.random.default_rng(4)


def font(p, s, w=900):
    f = ImageFont.truetype(p, s, layout_engine=ImageFont.Layout.RAQM)
    if p == F_AR: f.set_variation_by_axes([w])
    return f


def text_layer(txt, size, fill, path, track=0, rtl=False):
    f = font(path, size); kw = dict(direction='rtl', language='ar') if rtl else {}
    if track:
        ws = [f.getbbox(c)[2] - f.getbbox(c)[0] for c in txt]; bb = f.getbbox(txt)
        im = Image.new('L', (sum(ws) + track * (len(txt) - 1) + 80, bb[3] - bb[1] + 80)); d = ImageDraw.Draw(im); x = 40
        for c, w in zip(txt, ws):
            d.text((x - f.getbbox(c)[0], 40 - bb[1]), c, font=f, fill=255); x += w + track
    else:
        bb = f.getbbox(txt, **kw)
        im = Image.new('L', (bb[2] - bb[0] + 80, bb[3] - bb[1] + 80))
        ImageDraw.Draw(im).text((40 - bb[0], 40 - bb[1]), txt, font=f, fill=255, **kw)
    return im


def styled(mask, fill, glow=None, glow_r=18, stroke=0, stroke_col=(0, 0, 0), shadow=True):
    out = Image.new('RGBA', mask.size, (0, 0, 0, 0))
    if shadow:
        sh = Image.new('RGBA', mask.size, (0, 0, 0, 0)); sh.putalpha(mask.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * .9)))
        out.alpha_composite(sh, (0, 6))
    if glow:
        g = Image.new('RGBA', mask.size, glow + (0,)); g.putalpha(mask.filter(ImageFilter.GaussianBlur(glow_r)).point(lambda v: min(255, int(v * 1.6))))
        out.alpha_composite(g)
    if stroke:
        st = Image.new('RGBA', mask.size, stroke_col + (0,)); st.putalpha(mask.filter(ImageFilter.MaxFilter(stroke * 2 + 1)))
        out.alpha_composite(st)
    f = Image.new('RGBA', mask.size, fill + (0,)); f.putalpha(mask); out.alpha_composite(f)
    return out


def put(canvas, im, cx, cy):
    canvas.alpha_composite(im, (int(cx - im.size[0] / 2), int(cy - im.size[1] / 2)))


# ---------------------------------------------------------------- background
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
bg = np.zeros((H, W, 3), np.float32) + np.array([4, 7, 5], np.float32)
for cx, cy, r, col, k in [(980, 330, 520, GREEN, 0.55), (330, 380, 380, GREEN, 0.22), (1180, 650, 300, RED, 0.25)]:
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    bg += np.array(col, np.float32)[None, None] * (np.clip(1 - d, 0, 1) ** 2.2)[..., None] * k
img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert('RGBA')

# circuit traces
tr = Image.new('RGBA', (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(tr)
for _ in range(70):
    x, y = rng.integers(0, W), rng.integers(0, H)
    pts = [(x, y)]
    for _ in range(rng.integers(2, 5)):
        L = rng.integers(40, 160); dirn = rng.integers(0, 4)
        dx, dy = [(1, 0), (0, 1), (1, 1), (1, -1)][dirn]
        x, y = x + dx * L, y + dy * L; pts.append((x, y))
    a = int(rng.integers(25, 60))
    td.line(pts, fill=GREEN + (a,), width=2)
    td.ellipse([x - 4, y - 4, x + 4, y + 4], outline=GREEN + (a + 30,), width=2)
img.alpha_composite(tr)
img.alpha_composite(tr.filter(ImageFilter.GaussianBlur(4)))

# ---------------------------------------------------------------- cracked chip
S = 330
chip = Image.new('RGBA', (S + 120, S + 120), (0, 0, 0, 0)); cd = ImageDraw.Draw(chip); o = 60
for i in range(10):  # gold pins
    p = o + 30 + i * (S - 60) / 9
    for (x0, y0, x1, y1) in [(p - 7, o - 26, p + 7, o + 4), (p - 7, o + S - 4, p + 7, o + S + 26),
                             (o - 26, p - 7, o + 4, p + 7), (o + S - 4, p - 7, o + S + 26, p + 7)]:
        cd.rounded_rectangle([x0, y0, x1, y1], radius=3, fill=(196, 160, 70, 255))
cd.rounded_rectangle([o, o, o + S, o + S], radius=26, fill=(24, 28, 26, 255), outline=(90, 100, 95, 255), width=4)
cd.rounded_rectangle([o + 34, o + 34, o + S - 34, o + S - 34], radius=14, fill=(12, 16, 13, 255), outline=GREEN + (255,), width=3)
for i in range(8):
    for j in range(8):
        x0 = o + 50 + i * 29; y0 = o + 50 + j * 29
        on = rng.random() < 0.7
        cd.rectangle([x0, y0, x0 + 20, y0 + 20], fill=(GREEN + (200,)) if on else (40, 60, 30, 255))
glow = chip.filter(ImageFilter.GaussianBlur(16))
cd.rounded_rectangle([o + S / 2 - 78, o + S / 2 - 70, o + S / 2 + 78, o + S / 2 + 70], radius=16, fill=(10, 14, 11, 245), outline=GREEN + (255,), width=3)
lbl = styled(text_layer('AI', 104, WHITE, F_EN), WHITE, glow=LIME, glow_r=10, shadow=False)
chip.alpha_composite(lbl, (int((S + 120 - lbl.size[0]) / 2), int((S + 120 - lbl.size[1]) / 2)))
# crack: split along a jagged line and offset the halves
pts = [(o + S * 0.70, o + 2)]
y = o + 2
while y < o + S - 40:
    y += rng.uniform(25, 45); pts.append((o + S * 0.55 + rng.uniform(-45, 45) - (y - o) * 0.3, y))
pts.append((o + S * 0.22, o + S - 2))
mask = Image.new('L', chip.size, 0)
ImageDraw.Draw(mask).polygon(pts + [(chip.size[0], chip.size[1]), (chip.size[0], 0)], fill=255)
right = Image.new('RGBA', chip.size, (0, 0, 0, 0)); right.paste(chip, (0, 0), mask)
left = chip.copy(); left.putalpha(Image.fromarray(np.minimum(np.asarray(chip.getchannel('A')), 255 - np.asarray(mask))))
cracked = Image.new('RGBA', (chip.size[0] + 30, chip.size[1] + 30), (0, 0, 0, 0))
cracked.alpha_composite(glow, (10, 10))
cracked.alpha_composite(left, (4, 18)); cracked.alpha_composite(right, (22, 4))
crk = Image.new('RGBA', cracked.size, (0, 0, 0, 0))
ImageDraw.Draw(crk).line([(x + 13, y + 11) for x, y in pts], fill=RED + (255,), width=5, joint='curve')
cracked.alpha_composite(crk.filter(ImageFilter.GaussianBlur(9)))
cracked.alpha_composite(crk.filter(ImageFilter.GaussianBlur(3)))
cracked.alpha_composite(crk)
cracked = cracked.rotate(-10, Image.BICUBIC, expand=True)
put(img, cracked, 545, 335)

# sparks from the crack
sp = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sp)
for _ in range(60):
    a = rng.uniform(0, 2 * math.pi); r = rng.uniform(30, 230)
    x, y = 560 + math.cos(a) * r, 350 + math.sin(a) * r * 0.8
    rr = rng.uniform(1.5, 4)
    sd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, int(rng.uniform(80, 200)), 40, int(rng.uniform(120, 255))))
img.alpha_composite(sp.filter(ImageFilter.GaussianBlur(1)))

# ---------------------------------------------------------------- presenter (right)
person = Image.open(sys.argv[1]).convert('RGBA')
person = person.crop((100, 430, 1020, 1560))
ph = 820; person = person.resize((int(person.size[0] * ph / person.size[1]), ph), Image.LANCZOS)
pa = np.asarray(person).astype(np.float32)
rgb = pa[..., :3] / 255
rgb = np.clip((rgb - 0.5) * 1.12 + 0.5, 0, 1)                         # contrast
rgb = rgb * np.array([0.96, 1.0, 0.96])                                  # cool the warm room light a touch
alpha = pa[..., 3] / 255
# rim light: green on the left edge, red on the right edge
edge = np.asarray(person.getchannel('A').filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
rim = np.clip(alpha - edge, 0, 1) * 2.2
xs = np.linspace(0, 1, person.size[0])[None, :]
rimcol = np.array(LIME, np.float32)[None, None] / 255 * (1 - xs)[..., None] + np.array(RED, np.float32)[None, None] / 255 * xs[..., None]
rgb = np.clip(rgb + rim[..., None] * rimcol * 0.9, 0, 1)
person = Image.fromarray(np.dstack([rgb * 255, alpha * 255]).astype(np.uint8), 'RGBA')
px = W - person.size[0] + 110; py = H - ph + 175
halo = Image.new('RGBA', person.size, GREEN + (0,)); halo.putalpha(person.getchannel('A').filter(ImageFilter.GaussianBlur(30)).point(lambda v: int(v * .6)))
img.alpha_composite(halo, (px, py))
img.alpha_composite(person, (px, py))

# ---------------------------------------------------------------- typography
nv = styled(text_layer('NVIDIA', 178, WHITE, F_EN, track=10), WHITE, glow=GREEN, glow_r=22, stroke=3, stroke_col=(0, 0, 0))
img.alpha_composite(nv, (28, -12))
ar1 = text_layer('اهتزّ', 112, WHITE, F_AR, rtl=True)
ar2 = text_layer('العرش!', 112, WHITE, F_AR, rtl=True)
t1 = styled(ar1, WHITE, stroke=5, stroke_col=(0, 0, 0))
t2 = styled(ar2, WHITE, glow=RED, glow_r=20, stroke=5, stroke_col=(0, 0, 0))
# red slab behind "العرش!"
slab = Image.new('RGBA', (t2.size[0] - 30, 132), (0, 0, 0, 0))
ImageDraw.Draw(slab).polygon([(18, 0), (slab.size[0], 0), (slab.size[0] - 18, 132), (0, 132)], fill=RED + (255,))
by = 522
img.alpha_composite(slab, (40, by - 4))
img.alpha_composite(styled(ar2, WHITE, stroke=0), (40 + 15, by - 32))
img.alpha_composite(t1, (40 + t2.size[0] - 40, by - 36))

img.convert('RGB').save(sys.argv[3], quality=95, subsampling=0)
print('ok')
