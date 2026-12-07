"""Reel cover 1080x1920. Headline kept inside the centre 1080x1440 (3:4) area so the profile-grid crop still reads."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import textfx as T
ROOT = os.path.join(HERE, "..")
W, H = 1080, 1920

base = Image.open(os.environ.get("COVER_FRAME", os.path.join(ROOT, "assets", "cover_frame_21.15s.png"))).convert("RGBA")
cv = base.copy()

# cinematic darkening overlays (top vignette + heavy bottom gradient), red tint at the bottom
g = np.zeros((H, W, 4), np.uint8)
y = np.arange(H)[:, None]
bottom = np.clip((y - 860) / 480, 0, 1) ** 1.2
top = np.clip((260 - y) / 260, 0, 1) * 0.55
g[..., 0] = (30 * bottom).astype(np.uint8)
g[..., 3] = (255 * np.clip(bottom * 0.93 + top, 0, 1)).astype(np.uint8) * np.ones((1, W), np.uint8)
cv.alpha_composite(Image.fromarray(g, "RGBA"))
x = np.abs(np.arange(W) - W / 2)[None, :] / (W / 2)
vig = np.zeros((H, W, 4), np.uint8); vig[..., 3] = (110 * np.clip(x - 0.55, 0, 1) / 0.45).astype(np.uint8)
cv.alpha_composite(Image.fromarray(vig, "RGBA"))

# real archival photo strip: martyrs stencils, red duotone, torn edges
ph = Image.open(os.path.join(ROOT, "assets", "martyrs_stencil.jpg")).convert("L")
ph = ph.crop((380, 200, 2047, 680)).resize((1080, 300), Image.LANCZOS)
ph = ImageEnhance.Contrast(ph).enhance(1.5)
a = np.array(ph).astype(np.float32) / 255
duo = np.stack([40 + 215 * a, 8 + 40 * a, 12 + 40 * a], -1).astype(np.uint8)
strip = Image.fromarray(duo).convert("RGBA")
rng = np.random.default_rng(5)
mask = Image.new("L", strip.size, 255); md = ImageDraw.Draw(mask)
for edge in (0, 1):
    pts = [(0, 0 if edge == 0 else 300)]
    for xx in range(0, 1081, 18):
        yy = rng.integers(0, 16)
        pts.append((xx, yy if edge == 0 else 300 - yy))
    pts.append((1080, 0 if edge == 0 else 300))
    md.polygon(pts, fill=0)
strip.putalpha(mask)
cv.alpha_composite(strip, (0, 975))
cr = T.text_img("Photo: Flickr · CC BY", 18, (220, 220, 220), "SemiBold", pad=3)
cv.alpha_composite(cr, (14, 975 + 22))

# top kicker
k = T.pill("قصة حقيقية | بورسعيد ٢٠١٢", 44, T.WHITE, (220, 20, 35, 245), "Black", 30, 10)
T.paste_c(cv, k, 540, 335)

# big 72 + headline
n72 = T.glow(T.pad_canvas(T.text_img("٧٢", 330, T.RED, "Black", stroke=12, stroke_col=(0, 0, 0)), 40), 34, (255, 0, 20), 1.7)
T.paste_c(cv, n72, 240, 1360)
l1 = T.text_img("شاب طلعوا", 88, T.WHITE, "Black", stroke=7, shadow=8)
l2 = T.text_img("يحضروا مباراة…", 88, T.WHITE, "Black", stroke=7, shadow=8)
l3 = T.text_img("وما رجعوا", 104, T.RED, "Black", stroke=8, shadow=8)
T.paste_c(cv, l1, 760, 1268); T.paste_c(cv, l2, 720, 1358); T.paste_c(cv, l3, 735, 1455)

# question box with lock
q = T.text_img("مين سكّر الباب عليهم؟", 80, (15, 15, 15), "Black", pad=6)
box = Image.new("RGBA", (q.width + 170, q.height + 40)); bd = ImageDraw.Draw(box)
bd.rounded_rectangle([0, 0, box.width - 1, box.height - 1], 20, fill=(255, 210, 0, 255))
box.alpha_composite(q, (40, 20))
T.lock_icon(box, (box.width - 70, box.height // 2 - 8), 70, (200, 20, 35, 255))
box = box.rotate(-2, Image.BICUBIC, expand=True)
T.paste_c(cv, box, 540, 1615)

out = os.environ.get("COVER_OUT", os.path.join(ROOT, "thumb", "PortSaid_2012_Thumbnail.jpg"))
cv.convert("RGB").save(out, quality=95)
# preview of the profile-grid crop (3:4 centre)
cv.convert("RGB").crop((0, 240, 1080, 1680)).save(os.path.join(ROOT, "thumb", "grid_preview_3x4.jpg"), quality=90)
print(out)
