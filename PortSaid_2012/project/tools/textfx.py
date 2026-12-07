"""Typography + small graphic helpers (PIL, RAQM shaping for Arabic)."""
import os, math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts")
WHITE, RED, YELLOW, BLACK = (255, 255, 255), (235, 30, 45), (255, 210, 0), (0, 0, 0)


@lru_cache(None)
def font(size, weight="Black", family="Cairo"):
    if family == "Cairo":
        f = ImageFont.truetype(os.path.join(FD, "Cairo.ttf"), size, layout_engine=ImageFont.Layout.RAQM)
        f.set_variation_by_name(weight)
    else:
        f = ImageFont.truetype(os.path.join(FD, family), size, layout_engine=ImageFont.Layout.RAQM)
    return f


def is_ar(s):
    return any("؀" <= c <= "ۿ" for c in s)


@lru_cache(4096)
def text_img(s, size, color=WHITE, weight="Black", stroke=0, stroke_col=BLACK, shadow=0, family="Cairo", pad=None):
    f = font(size, weight, family)
    kw = dict(direction="rtl", language="ar") if is_ar(s) else {}
    l, t, r, b = f.getbbox(s, stroke_width=stroke, **kw)
    p = pad if pad is not None else max(8, stroke + shadow * 2 + 6)
    W, H = r - l + 2 * p, b - t + 2 * p
    im = Image.new("RGBA", (W, H))
    if shadow:
        sh = Image.new("RGBA", (W, H)); ImageDraw.Draw(sh).text((p - l, p - t + shadow // 2), s, font=f, fill=(0, 0, 0, 200), stroke_width=stroke + 2, stroke_fill=(0, 0, 0, 200), **kw)
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(shadow)))
    ImageDraw.Draw(im).text((p - l, p - t), s, font=f, fill=color, stroke_width=stroke, stroke_fill=stroke_col, **kw)
    return im


def scaled(im, s):
    if abs(s - 1) < 1e-3: return im
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def with_alpha(im, a):
    if a >= 0.999: return im
    im = im.copy(); al = im.getchannel("A").point(lambda v: int(v * max(0, a))); im.putalpha(al); return im


def paste_c(canvas, im, cx, cy, alpha=1.0):
    if alpha <= 0.003 or im is None: return
    im = with_alpha(im, alpha)
    x, y = int(cx - im.width / 2), int(cy - im.height / 2)
    canvas.alpha_composite(im, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))


def ease_out(x):
    x = min(max(x, 0), 1); return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(max(x, 0), 1); return x * x * (3 - 2 * x)


def back_out(x, s=1.9):
    x = min(max(x, 0), 1); x -= 1; return x * x * ((s + 1) * x + s) + 1


def lock_icon(canvas, center, size, col):
    cx, cy = center; d = ImageDraw.Draw(canvas, "RGBA")
    w = size * 0.8; h = size * 0.6
    d.arc([cx - w * 0.32, cy - h * 1.05, cx + w * 0.32, cy - h * 0.0 + 4], 180, 360, fill=col, width=max(3, int(size / 10)))
    d.line([(cx - w * 0.32 + 2, cy - h * 0.5), (cx - w * 0.32 + 2, cy)], fill=col, width=max(3, int(size / 10)))
    d.line([(cx + w * 0.32 - 2, cy - h * 0.5), (cx + w * 0.32 - 2, cy)], fill=col, width=max(3, int(size / 10)))
    d.rounded_rectangle([cx - w / 2, cy - 2, cx + w / 2, cy + h], radius=int(size / 10), fill=col)
    d.ellipse([cx - size * 0.07, cy + h * 0.3, cx + size * 0.07, cy + h * 0.3 + size * 0.14], fill=(0, 0, 0, 255))


def pill(text, size, fg=WHITE, bg=(235, 30, 45, 235), weight="Black", padx=26, pady=10):
    t = text_img(text, size, fg, weight, pad=4)
    im = Image.new("RGBA", (t.width + 2 * padx, t.height + 2 * pady))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=im.height // 2 if False else 10, fill=bg)
    im.alpha_composite(t, (padx, pady)); return im


def glow(im, radius=18, col=(255, 30, 40), strength=1.0):
    a = im.getchannel("A").filter(ImageFilter.GaussianBlur(radius))
    g = Image.new("RGBA", im.size, col + (0,)); g.putalpha(a.point(lambda v: int(min(255, v * strength))))
    out = Image.alpha_composite(g, im); return out


def pad_canvas(im, p):
    c = Image.new("RGBA", (im.width + 2 * p, im.height + 2 * p)); c.alpha_composite(im, (p, p)); return c
