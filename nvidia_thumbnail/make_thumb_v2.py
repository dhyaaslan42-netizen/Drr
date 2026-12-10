"""YouTube thumbnail v2 (1280x720), no presenter: 3D cracked AI chip + falling crown, volumetric light, bloom."""
import sys, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720
GREEN = (118, 185, 0); LIME = (190, 255, 70); RED = (240, 30, 40); ORANGE = (255, 120, 20); GOLD = (255, 196, 60)
WHITE = (255, 255, 255)
ASSETS = sys.argv[1]; OUT = sys.argv[2]
F_AR = f'{ASSETS}/Alexandria.ttf'; F_EN = f'{ASSETS}/Anton.ttf'
rng = np.random.default_rng(21)


def font(p, s, w=900):
    f = ImageFont.truetype(p, s, layout_engine=ImageFont.Layout.RAQM)
    if p == F_AR: f.set_variation_by_axes([w])
    return f


def mask_text(txt, size, path, track=0, rtl=False):
    f = font(path, size); kw = dict(direction='rtl', language='ar') if rtl else {}
    if track:
        ws = [f.getbbox(c)[2] - f.getbbox(c)[0] for c in txt]; bb = f.getbbox(txt)
        im = Image.new('L', (sum(ws) + track * (len(txt) - 1) + 100, bb[3] - bb[1] + 100)); d = ImageDraw.Draw(im); x = 50
        for c, w in zip(txt, ws):
            d.text((x - f.getbbox(c)[0], 50 - bb[1]), c, font=f, fill=255); x += w + track
        return im
    bb = f.getbbox(txt, **kw)
    im = Image.new('L', (bb[2] - bb[0] + 100, bb[3] - bb[1] + 100))
    ImageDraw.Draw(im).text((50 - bb[0], 50 - bb[1]), txt, font=f, fill=255, **kw)
    return im


def grad_fill(mask, top, bottom):
    h = mask.size[1]
    g = np.linspace(0, 1, h)[:, None, None]
    arr = (np.array(top)[None, None] * (1 - g) + np.array(bottom)[None, None] * g) * np.ones((h, mask.size[0], 1))
    im = Image.fromarray(arr.astype(np.uint8)).convert('RGBA'); im.putalpha(mask); return im


def colored(mask, col, a=1.0):
    im = Image.new('RGBA', mask.size, col + (0,)); im.putalpha(mask.point(lambda v: int(v * a))); return im


def glow(mask, col, r, gain=1.6):
    return colored(mask.filter(ImageFilter.GaussianBlur(r)).point(lambda v: min(255, int(v * gain))), col)


def put(canvas, im, cx, cy):
    canvas.alpha_composite(im, (int(cx - im.size[0] / 2), int(cy - im.size[1] / 2)))


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
CX, CY = 880, 330  # chip centre

# ---------------------------------------------------------------- background: deep gradient + light pools
bg = np.zeros((H, W, 3), np.float32)
bg += np.array([3, 10, 8], np.float32)
bg += (np.array([10, 40, 30], np.float32) * (1 - yy / H)[..., None])
for cx, cy, r, col, k in [(CX, CY, 620, GREEN, 0.75), (CX, CY, 260, LIME, 0.45), (180, 120, 420, (0, 120, 110), 0.35),
                          (CX + 60, CY + 40, 300, ORANGE, 0.20), (1250, 700, 380, RED, 0.22)]:
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    bg += np.array(col, np.float32) * (np.clip(1 - d, 0, 1) ** 2.0)[..., None] * k
# volumetric rays from the chip
ang = np.arctan2(yy - CY, xx - CX); dist = np.sqrt((xx - CX) ** 2 + (yy - CY) ** 2)
rays = (0.5 + 0.5 * np.sin(ang * 11 + 0.7)) ** 6 + 0.6 * (0.5 + 0.5 * np.sin(ang * 7 - 1.3)) ** 8
rays *= np.exp(-dist / 520) * np.clip((dist - 120) / 120, 0, 1)
bg += np.array(LIME, np.float32) * rays[..., None] * 0.38
img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert('RGBA')

# perspective floor grid (glowing)
grid = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(grid)
hz = 540; vx = CX
for i in range(-18, 19):
    gd.line([(vx + i * 14, hz), (vx + i * 170, H + 40)], fill=GREEN + (110,), width=2)
for k in range(1, 9):
    y = hz + (H - hz) * (k / 8) ** 1.8
    gd.line([(0, y), (W, y)], fill=GREEN + (int(40 + 90 * k / 8),), width=2)
fade = Image.fromarray((np.clip((yy - hz) / 80, 0, 1) * np.clip(1 - np.abs(xx - vx) / 900, 0, 1) * 255).astype(np.uint8))
grid.putalpha(Image.fromarray(np.minimum(np.asarray(grid.getchannel('A')), np.asarray(fade))))
img.alpha_composite(grid.filter(ImageFilter.GaussianBlur(3)))
img.alpha_composite(grid)

# bokeh
bk = Image.new('RGBA', (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(bk)
for _ in range(55):
    x, y = rng.uniform(0, W), rng.uniform(0, 520); r = rng.uniform(4, 22)
    col = [LIME, GOLD, (90, 255, 200)][rng.integers(0, 3)]
    bd.ellipse([x - r, y - r, x + r, y + r], fill=col + (int(rng.uniform(25, 90)),), outline=col + (int(rng.uniform(60, 140)),), width=2)
img.alpha_composite(bk.filter(ImageFilter.GaussianBlur(2.5)))

# ---------------------------------------------------------------- 3D chip
S = 400; P = 70
top = Image.new('RGBA', (S + 2 * P, S + 2 * P), (0, 0, 0, 0)); cd = ImageDraw.Draw(top); o = P
for i in range(12):
    p = o + 28 + i * (S - 56) / 11
    for (x0, y0, x1, y1) in [(p - 7, o - 30, p + 7, o + 4), (p - 7, o + S - 4, p + 7, o + S + 30),
                             (o - 30, p - 7, o + 4, p + 7), (o + S - 4, p - 7, o + S + 30, p + 7)]:
        cd.rounded_rectangle([x0, y0, x1, y1], radius=3, fill=(214, 172, 74, 255))
# heat spreader with metallic gradient
spread = Image.new('L', top.size, 0); ImageDraw.Draw(spread).rounded_rectangle([o, o, o + S, o + S], radius=30, fill=255)
top.alpha_composite(grad_fill(spread, (78, 90, 86), (22, 26, 25)))
cd.rounded_rectangle([o, o, o + S, o + S], radius=30, outline=(150, 170, 160, 255), width=4)
cd.rounded_rectangle([o + 40, o + 40, o + S - 40, o + S - 40], radius=16, fill=(8, 14, 10, 255), outline=LIME + (255,), width=4)
for i in range(9):
    for j in range(9):
        x0 = o + 56 + i * 33; y0 = o + 56 + j * 33
        lit = rng.random()
        cd.rounded_rectangle([x0, y0, x0 + 24, y0 + 24], radius=4,
                             fill=(int(80 + 110 * lit), int(150 + 105 * lit), int(10 + 50 * lit), 255) if lit > 0.25 else (30, 52, 22, 255))
cd.rounded_rectangle([o + S / 2 - 86, o + S / 2 - 74, o + S / 2 + 86, o + S / 2 + 74], radius=18, fill=(6, 10, 8, 250), outline=LIME + (255,), width=4)
ai = mask_text('AI', 120, F_EN)
top.alpha_composite(glow(ai, LIME, 12, 2.0), (int((top.size[0] - ai.size[0]) / 2), int((top.size[1] - ai.size[1]) / 2)))
top.alpha_composite(grad_fill(ai, (255, 255, 255), (200, 255, 150)), (int((top.size[0] - ai.size[0]) / 2), int((top.size[1] - ai.size[1]) / 2)))
# glossy sheen
sheen = Image.new('L', top.size, 0); ImageDraw.Draw(sheen).polygon([(o, o + 40), (o + 170, o), (o + 300, o), (o, o + 260)], fill=60)
sheen = Image.fromarray(np.minimum(np.asarray(sheen.filter(ImageFilter.GaussianBlur(20))), np.asarray(spread)))
top.alpha_composite(colored(sheen, WHITE))

# crack: two halves pushed apart, molten edge
pts = [(o + S * 0.72, o - 10)]
y = o - 10
while y < o + S - 30:
    y += rng.uniform(26, 44); pts.append((o + S * 0.56 + rng.uniform(-40, 40) - (y - o) * 0.32, y))
pts.append((o + S * 0.18, o + S + 10))
m = Image.new('L', top.size, 0); ImageDraw.Draw(m).polygon(pts + [(top.size[0], top.size[1]), (top.size[0], 0)], fill=255)
ma = np.asarray(m); ta = np.asarray(top.getchannel('A'))
rhalf = top.copy(); rhalf.putalpha(Image.fromarray(np.minimum(ta, ma)))
lhalf = top.copy(); lhalf.putalpha(Image.fromarray(np.minimum(ta, 255 - ma)))


def warp(im):
    """tilt toward the viewer: simple perspective (top edge narrower)"""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[w * 0.07, h * 0.06], [w * 0.95, 0], [w * 0.99, h * 0.86], [w * 0.0, h * 0.93]])
    M = cv2.getPerspectiveTransform(src, dst)
    return Image.fromarray(cv2.warpPerspective(a, M, (w, h), flags=cv2.INTER_LINEAR).astype(np.uint8), "RGBA")


def slab_of(half):
    """extrude: dark copies stacked downward for thickness"""
    out = Image.new('RGBA', (half.size[0], half.size[1] + 30), (0, 0, 0, 0))
    a = half.getchannel('A')
    for k in range(18, 0, -1):
        out.alpha_composite(colored(a, (int(20 + k * 2), int(30 + k * 3), int(24 + k * 2))), (0, k))
    out.alpha_composite(half)
    return out


L = slab_of(warp(lhalf)); R = slab_of(warp(rhalf))
chip = Image.new('RGBA', (L.size[0] + 60, L.size[1] + 60), (0, 0, 0, 0))
# lava light in the gap
gap = Image.new('L', chip.size, 0)
cl = Image.new('L', top.size, 0); ImageDraw.Draw(cl).line(pts, fill=255, width=10, joint='curve')
cl = Image.fromarray(np.minimum(np.asarray(cl), ta))                  # only inside the chip
seam = warp(Image.merge('RGBA', [cl] * 4)).getchannel('A')
gap.paste(seam, (24, 30))
chip.alpha_composite(glow(gap, ORANGE, 26, 3.0))
chip.alpha_composite(glow(gap, RED, 10, 2.5))
chip.alpha_composite(L, (6, 42))
chip.alpha_composite(R, (40, 14))
core = colored(gap.filter(ImageFilter.GaussianBlur(2)), (255, 230, 150))
chip.alpha_composite(core)
chip = chip.rotate(-8, Image.BICUBIC, expand=True)
# light pool + reflection on the floor
pool = Image.new('L', (W, H), 0); ImageDraw.Draw(pool).ellipse([CX - 330, 560, CX + 330, 680], fill=200)
img.alpha_composite(colored(pool.filter(ImageFilter.GaussianBlur(40)), LIME, 0.55))
refl = chip.transpose(Image.FLIP_TOP_BOTTOM).resize((chip.size[0], int(chip.size[1] * 0.45)))
ra = np.asarray(refl.getchannel('A')).astype(np.float32) * np.linspace(0.35, 0, refl.size[1])[:, None]
refl.putalpha(Image.fromarray(ra.astype(np.uint8)))
img.alpha_composite(refl.filter(ImageFilter.GaussianBlur(3)), (int(CX - refl.size[0] / 2), 575))
put(img, glow(chip.getchannel('A'), LIME, 30, 0.9), CX, CY)
put(img, chip, CX, CY)

# ---------------------------------------------------------------- falling crown
cw, ch = 300, 210
cm = Image.new('L', (cw, ch), 0); dm = ImageDraw.Draw(cm)
dm.polygon([(10, 200), (10, 70), (70, 125), (150, 20), (230, 125), (290, 70), (290, 200)], fill=255)
crown = grad_fill(cm, (255, 236, 140), (170, 105, 20))
cd2 = ImageDraw.Draw(crown)
cd2.rectangle([10, 165, 290, 200], fill=(150, 92, 18, 255))
cd2.line([(10, 165), (290, 165)], fill=(255, 240, 170, 255), width=4)
for (x, y) in ((10, 66), (150, 16), (290, 66)):
    cd2.ellipse([x - 16, y - 16, x + 16, y + 16], fill=(255, 225, 110, 255), outline=(140, 90, 20, 255), width=3)
for k, x in enumerate((70, 150, 230)):
    col = (60, 255, 120) if k != 1 else (255, 50, 60)
    cd2.ellipse([x - 18, 168, x + 18, 198], fill=col + (255,), outline=(90, 60, 10, 255), width=3)
crown = crown.resize((int(crown.size[0] * 0.62), int(crown.size[1] * 0.62)), Image.LANCZOS).rotate(28, Image.BICUBIC, expand=True)
ccx, ccy = CX - 250, 120
for k in range(5, 0, -1):  # motion trail upward (it is falling)
    t = colored(crown.getchannel('A'), GOLD, 0.10 * (6 - k) / 5)
    put(img, t.filter(ImageFilter.GaussianBlur(4)), ccx + k * 6, ccy - k * 22)
put(img, glow(crown.getchannel('A'), GOLD, 20, 1.2), ccx, ccy)
put(img, crown, ccx, ccy)

# ---------------------------------------------------------------- sparks (streaks)
sp = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sp)
for _ in range(55):
    a = rng.uniform(-math.pi, math.pi); r0 = rng.uniform(170, 230); r1 = r0 + rng.uniform(30, 110)
    x0, y0 = CX + math.cos(a) * r0, CY + math.sin(a) * r0 * 0.8
    x1, y1 = CX + math.cos(a) * r1, CY + math.sin(a) * r1 * 0.8 + rng.uniform(0, 30)
    col = (255, int(rng.uniform(110, 230)), int(rng.uniform(20, 80)))
    sd.line([(x0, y0), (x1, y1)], fill=col + (int(rng.uniform(140, 255)),), width=int(rng.integers(2, 4)))
img.alpha_composite(sp.filter(ImageFilter.GaussianBlur(3)))
img.alpha_composite(sp)

# ---------------------------------------------------------------- bloom + grade + vignette
f = np.asarray(img.convert('RGB')).astype(np.float32) / 255
lum = f.mean(axis=2, keepdims=True)
bright = np.clip((lum - 0.55) / 0.45, 0, 1) * f
bloom = cv2.GaussianBlur(bright, (0, 0), 18) * 0.9 + cv2.GaussianBlur(bright, (0, 0), 6) * 0.5
f = 1 - (1 - f) * (1 - np.clip(bloom, 0, 1))                       # screen blend
g = f.mean(axis=2, keepdims=True); f = g + (f - g) * 1.18             # saturation
f = np.clip((f - 0.5) * 1.08 + 0.5, 0, 1)
v = np.sqrt(((xx - W / 2) / (W * 0.7)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2)
f *= (1 - np.clip(v - 0.55, 0, 1) * 0.9)[..., None]
img = Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
# ---------------------------------------------------------------- typography
nv = mask_text('NVIDIA', 190, F_EN, track=8)
img.alpha_composite(glow(nv, GREEN, 22, 1.5), (0, -30))
img.alpha_composite(colored(nv.filter(ImageFilter.MaxFilter(9)), (0, 0, 0), 0.85), (0, -30))
for k in range(10, 0, -1):  # extruded depth
    img.alpha_composite(colored(nv, (10, int(30 + k * 4), 10)), (k, -30 + k))
img.alpha_composite(grad_fill(nv, (255, 255, 255), (170, 240, 60)), (0, -30))

a1 = mask_text('اهتزّ', 122, F_AR, rtl=True)
a2 = mask_text('العرش!', 122, F_AR, rtl=True)
bx, by = 30, 440
slab = Image.new('RGBA', (a2.size[0] - 50, 140), (0, 0, 0, 0))
ImageDraw.Draw(slab).polygon([(22, 0), (slab.size[0], 0), (slab.size[0] - 22, 140), (0, 140)], fill=RED + (255,))
slab = Image.alpha_composite(glow(slab.getchannel('A'), RED, 22, 1.2), slab)
img.alpha_composite(slab, (bx, by + 60))
for k in range(6, 0, -1):
    img.alpha_composite(colored(a2, (90, 0, 8)), (bx + 20 + k, by + 22 + k))
img.alpha_composite(grad_fill(a2, (255, 255, 255), (255, 225, 225)), (bx + 20, by + 22))
x1 = bx + a2.size[0] - 70
img.alpha_composite(colored(a1.filter(ImageFilter.MaxFilter(9)), (0, 0, 0), 0.9), (x1, by + 18))
img.alpha_composite(grad_fill(a1, (255, 255, 255), (220, 255, 190)), (x1, by + 18))

img.convert('RGB').save(OUT, quality=95, subsampling=0)
print('ok')
