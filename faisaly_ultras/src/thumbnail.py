"""Reel cover (1080x1920). Key content kept inside the centre 1080x1350 area so the profile-grid crop (4:5) still reads."""
import sys, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from render import (text_rgba, paste, glow_of, padded, F_EN, BLUE, SKY, WHITE, LOGO, VIG3, W, H, SOURCES)


def grab(src, t, vf=None):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(t), '-i', SOURCES[src], '-frames:v', '1']
    if vf: cmd += ['-vf', vf]
    raw = subprocess.run(cmd + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    return raw


# ---- base: the presenter's own frame (background untouched), gentle push-in on the face
raw = grab('A', 5.9)
f = np.frombuffer(raw, np.uint8).reshape(H, W, 3).astype(np.float32) / 255
s, cx, cy = 1.14, 535, 760
M = np.float32([[s, 0, (1 - s) * cx], [0, s, (1 - s) * cy + 40]])
f = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
f = np.clip((f - 0.5) * 1.06 + 0.5, 0, 1)                      # a touch of contrast only
yy = np.linspace(0, 1, H)[:, None, None]
bottom = np.clip((yy - 0.50) / 0.38, 0, 1) ** 1.3              # deep navy fade for the title
top = np.clip((0.20 - yy) / 0.20, 0, 1) ** 1.5
navy = np.array([3, 9, 22], np.float32) / 255
f = f * (1 - bottom * 0.93) + navy * bottom * 0.93
f = f * (1 - top * 0.55) + navy * top * 0.55
f = f * (1 - VIG3 * 0.35)
img = Image.fromarray((f * 255).astype(np.uint8)).convert('RGBA')
L = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)

# ---- stadium print (real supporters' footage), tilted, behind the title
b = np.frombuffer(grab('b1', 6.6, 'scale=1080:1920'), np.uint8).reshape(H, W, 3)
ph = Image.fromarray(b).crop((90, 520, 990, 1240)).resize((430, 344), Image.LANCZOS).convert('RGBA')
card = Image.new('RGBA', (430 + 28, 344 + 28), (245, 243, 238, 255)); card.alpha_composite(ph, (14, 14))
sh = Image.new('RGBA', (card.size[0] + 80, card.size[1] + 80), (0, 0, 0, 0))
ImageDraw.Draw(sh).rectangle([40, 40, 40 + card.size[0], 40 + card.size[1]], fill=(0, 0, 0, 170))
sh = sh.filter(ImageFilter.GaussianBlur(16))
paste(L, sh.rotate(7, Image.BICUBIC, expand=True), 835 + 12, 1095 + 16, 0.86, 1)
paste(L, card.rotate(7, Image.BICUBIC, expand=True), 835, 1095, 0.86, 1)

def put(im, cx, cy, sc=1.0):
    """paste so that the glyph box (not the padded image) is centred on cx,cy"""
    c = im.info['core']
    ox = (c[0] + c[2] / 2) - im.size[0] / 2
    oy = (c[1] + c[3] / 2) - im.size[1] / 2
    paste(L, im, cx - ox * sc, cy - oy * sc, sc, 1)


# ---- kicker: logo + series name
logo = LOGO.resize((118, int(118 * LOGO.size[1] / LOGO.size[0])), Image.LANCZOS)
kick = text_rgba('ولادة ألتراس الفيصلي', 58, WHITE, wght=800)
kw = kick.info['core'][2] + 26 + logo.size[0]
x0 = W / 2 + kw / 2
paste(L, glow_of(padded(logo, 40), BLUE, 14, 1.2), x0 - logo.size[0] / 2, 372, 1, 0.8)
paste(L, logo, x0 - logo.size[0] / 2, 372, 1, 1)
put(kick, x0 - logo.size[0] - 26 - kick.info['core'][2] / 2, 372)
d.line([(W / 2 - 250, 452), (W / 2 + 250, 452)], fill=BLUE + (230,), width=4)

# ---- title
t1b = text_rgba('شباب', 172, BLUE, glow=BLUE)
t1a = text_rgba('عشر', 172, WHITE)
t2 = text_rgba('بس؟!', 172, WHITE)
wa, wb = t1a.info['core'][2], t1b.info['core'][2]
gap = 40
line_w = wa + wb + gap
right = W / 2 + line_w / 2
put(t1a, right - wa / 2, 1300)
put(t1b, right - wa - gap - wb / 2, 1300)
put(t2, W / 2, 1455)
sub = text_rgba('غيّروا شكل المدرج الأردني', 54, SKY, wght=700)
put(sub, W / 2, 1592)

# ---- chips: year + part
def chip(text, fill, fg, font=F_EN, size=58, padx=30, h=86):
    t = text_rgba(text, size, fg, font, shadow=False, track=4 if font == F_EN else 0)
    w = t.info['core'][2] + 2 * padx
    c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(c).rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=fill)
    c.alpha_composite(t, ((w - t.size[0]) // 2, (h - t.size[1]) // 2))
    return c

c1 = chip('2013', BLUE + (255,), WHITE)
c2 = chip('PART 1', (255, 255, 255, 235), (6, 14, 30))
paste(L, c1, 190, 1060, 1, 1, 6)
paste(L, c2, 215, 1160, 1, 1, 6)

img.alpha_composite(L)
out = sys.argv[1]
img.convert('RGB').save(out, quality=95, subsampling=0)
# 4:5 grid preview
img.convert('RGB').crop((0, 285, 1080, 1635)).save(out.replace('.jpg', '_grid4x5.jpg'), quality=92)
print('ok')
