"""Frame renderer: grade, motion, transitions, motion graphics and word-synced captions over the base plate."""
import os, sys, math, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from common import *

# ---------------------------------------------------------------- palette / fonts
BLUE = (63, 169, 245)
SKY = (120, 200, 255)
WHITE = (255, 255, 255)
RED = (255, 59, 59)
NAVY = (4, 10, 24)
QYELLOW = (255, 204, 0)
F_AR = f'{ASSETS}/Alexandria.ttf'
F_EN = f'{ASSETS}/Anton.ttf'
_fc = {}


def font(path, size, wght=900):
    k = (path, size, wght)
    if k not in _fc:
        f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
        if path == F_AR:
            f.set_variation_by_axes([wght])
        _fc[k] = f
    return _fc[k]


_tc = {}


def text_rgba(text, size, color, path=F_AR, wght=900, stroke=0, track=0, shadow=True, glow=None):
    """Tight RGBA image of text with soft shadow (+ optional colored glow)."""
    k = (text, size, color, path, wght, stroke, track, shadow, glow)
    if k in _tc:
        return _tc[k]
    f = font(path, size, wght)
    ar = any('؀' <= c <= 'ۿ' for c in text)
    kw = dict(direction='rtl', language='ar') if ar else {}
    pad = int(size * 0.6) + 30
    if track and not ar:
        widths = [f.getbbox(c)[2] - f.getbbox(c)[0] for c in text]
        tw = sum(widths) + track * (len(text) - 1)
        bb = f.getbbox(text)
        im = Image.new('L', (tw + 2 * pad, bb[3] - bb[1] + 2 * pad))
        d = ImageDraw.Draw(im); x = pad
        for c, w_ in zip(text, widths):
            cb = f.getbbox(c)
            d.text((x - cb[0], pad - bb[1]), c, font=f, fill=255); x += w_ + track
    else:
        bb = f.getbbox(text, **kw)
        im = Image.new('L', (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad))
        d = ImageDraw.Draw(im)
        d.text((pad - bb[0], pad - bb[1]), text, font=f, fill=255, stroke_width=0, **kw)
    a = im
    out = Image.new('RGBA', a.size, (0, 0, 0, 0))
    if shadow:
        sh = a.filter(ImageFilter.GaussianBlur(size * 0.10 + 4))
        sh = sh.point(lambda v: int(v * 0.85))
        sl = Image.new('RGBA', a.size, (0, 0, 0, 0)); sl.putalpha(sh)
        out.alpha_composite(sl, (0, int(size * 0.05)))
        # tight dark edge for readability on bright plates
        edge = a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.5)).point(lambda v: int(v * 0.6))
        el = Image.new('RGBA', a.size, (2, 6, 16, 0)); el.putalpha(edge)
        out.alpha_composite(el)
    if glow:
        g = a.filter(ImageFilter.GaussianBlur(size * 0.18)).point(lambda v: min(255, int(v * 1.1)))
        gl = Image.new('RGBA', a.size, glow + (0,)); gl.putalpha(g)
        out.alpha_composite(gl)
    fill = Image.new('RGBA', a.size, color + (0,)); fill.putalpha(a)
    out.alpha_composite(fill)
    bbox = out.getbbox()
    out = out.crop(bbox)
    # remember where the glyph box sits inside the crop (for baseline-consistent layout)
    out.info['core'] = (pad - bbox[0], pad - bbox[1], a.size[0] - 2 * pad, a.size[1] - 2 * pad)
    _tc[k] = out
    return out


def paste(layer, im, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if alpha <= 0.003 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3 or rot:
        w, h = im.size
        im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BICUBIC)
        if rot:
            im = im.rotate(rot, Image.BICUBIC, expand=True)
    if alpha < 0.999:
        a = im.getchannel('A').point(lambda v: int(v * alpha))
        im = im.copy(); im.putalpha(a)
    layer.alpha_composite(im, (int(cx - im.size[0] / 2), int(cy - im.size[1] / 2)))


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return x * x * (3 - 2 * x)
def back(x, s=1.9): x = clamp(x); x -= 1; return 1 + x * x * ((s + 1) * x + s)
def pop(u, d=0.22): return back(u / d) if u < d else 1.0


# ---------------------------------------------------------------- precomputed textures
rng = np.random.default_rng(7)
GRAIN = [cv2.resize(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
         for _ in range(6)]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H * 0.45) / (H * 0.58)) ** 2)
VIG = np.clip(_r - 0.55, 0, 1) ** 1.3  # 0 centre -> ~1 corners
VIG3 = VIG[..., None]


def radial_bg(c_in, c_out, cy=0.42):
    r = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * cy) / (H * 0.7)) ** 2)
    k = np.clip(r * 1.6, 0, 1)[..., None]
    return (np.array(c_in, np.float32) * (1 - k) + np.array(c_out, np.float32) * k) / 255.0


BG_NAVY = radial_bg((18, 44, 86), (2, 5, 12))
BG_DEEP = radial_bg((10, 26, 54), (1, 3, 8))

LOGO = Image.open(f'{ASSETS}/faisaly_logo.png').convert('RGBA')
LOGO_BIG = LOGO.resize((560, int(560 * LOGO.size[1] / LOGO.size[0])), Image.LANCZOS)
LOGO_MID = LOGO.resize((330, int(330 * LOGO.size[1] / LOGO.size[0])), Image.LANCZOS)
LOGO_SM = LOGO.resize((150, int(150 * LOGO.size[1] / LOGO.size[0])), Image.LANCZOS)


def glow_of(im, color, rad, strength=1.0):
    a = im.getchannel('A').filter(ImageFilter.GaussianBlur(rad)).point(lambda v: min(255, int(v * strength)))
    g = Image.new('RGBA', im.size, color + (0,)); g.putalpha(a)
    return g


def padded(im, p):
    o = Image.new('RGBA', (im.size[0] + 2 * p, im.size[1] + 2 * p), (0, 0, 0, 0)); o.alpha_composite(im, (p, p)); return o


_q = Image.open(f'{ASSETS}/qadsia_logo.webp').convert('RGBA')
QAD = _q.resize((int(330 * _q.size[0] / _q.size[1] * 0.92), int(330 * 0.92)), Image.LANCZOS)
QAD_G = glow_of(padded(QAD, 80), QYELLOW, 24, 1.1)
LOGO_BIG_G = glow_of(padded(LOGO_BIG, 120), BLUE, 40, 1.6)
LOGO_MID_G = glow_of(padded(LOGO_MID, 80), BLUE, 26, 1.4)

# burn-away noise field for the paper card
_n = cv2.resize(rng.random((24, 40)).astype(np.float32), (820, 520), interpolation=cv2.INTER_CUBIC)
_n2 = cv2.resize(rng.random((96, 160)).astype(np.float32), (820, 520), interpolation=cv2.INTER_CUBIC)
BURN_FIELD = (0.65 * _n + 0.35 * _n2)
BURN_FIELD = (BURN_FIELD - BURN_FIELD.min()) / (BURN_FIELD.max() - BURN_FIELD.min())
BURN_FIELD = 0.55 * BURN_FIELD + 0.45 * (1 - np.linspace(0, 1, 520)[:, None])  # burns from the bottom up


def make_paper(w, h, tone=(236, 229, 214)):
    base = np.ones((h, w, 3), np.float32) * np.array(tone, np.float32)
    n = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.2) * 6
    n2 = cv2.resize(rng.normal(0, 1, (h // 40 + 2, w // 40 + 2)).astype(np.float32), (w, h)) * 8
    base += (n + n2)[..., None]
    e = np.minimum(np.minimum(np.arange(w)[None, :], np.arange(w)[::-1][None, :]),
                   np.minimum(np.arange(h)[:, None], np.arange(h)[::-1][:, None])).astype(np.float32)
    base *= (0.86 + 0.14 * np.clip(e / 60, 0, 1))[..., None]
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert('RGBA')
    return im


PAPER = make_paper(820, 520)
_d = ImageDraw.Draw(PAPER)
_t = text_rgba('ULTRAS', 210, (14, 28, 52), F_EN, shadow=False, track=14)
PAPER.alpha_composite(_t, ((820 - _t.size[0]) // 2, 70))
_t = text_rgba('AL-FAISALY  ·  2006', 46, (60, 70, 90), F_EN, shadow=False, track=6)
PAPER.alpha_composite(_t, ((820 - _t.size[0]) // 2, 370))
_d.line([(110, 350), (710, 350)], fill=(40, 60, 100), width=3)

DOC = make_paper(780, 980, (240, 236, 226))


def figure_icon(h=230, color=(255, 255, 255)):
    w = int(h * 0.56)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    r = int(h * 0.15)
    d.ellipse([w / 2 - r, 0, w / 2 + r, 2 * r], fill=color + (255,))
    d.rounded_rectangle([w * 0.06, 2 * r + h * 0.04, w * 0.94, h], radius=int(w * 0.38), fill=color + (255,))
    return im


FIG = figure_icon()
FIG_G = glow_of(padded(FIG, 40), BLUE, 18, 1.8)


# ---------------------------------------------------------------- captions
CAP_Y = 1330
HOOK_Y = 860
MAXW = 820


def word_style(k, active):
    w, s, e, st = WORDS[k]
    if st == 'h':
        col = BLUE if k == 1 else WHITE
        return 148, col, (BLUE if k == 1 else None)
    if st == 'r':
        return 104, RED, RED
    if st == 'e':
        return 104, BLUE if active else SKY, BLUE
    return 88, BLUE if active else WHITE, None


def draw_captions(layer, t):
    ci = None
    for i in range(len(CHUNKS)):
        s, e = chunk_window(i)
        if s <= t < e:
            ci = i; break
    if ci is None:
        return
    ws = CHUNKS[ci]
    hook = WORDS[ws[0]][3] == 'h'
    # layout with every word of the chunk (stable positions), RTL, wrap to two lines if needed
    imgs = []
    for k in ws:
        size, col, glow = word_style(k, False)
        imgs.append(text_rgba(WORDS[k][0], size, col, glow=glow))
    gap = 26 if not hook else 60
    widths = [im.info['core'][2] for im in imgs]
    total = sum(widths) + gap * (len(ws) - 1)
    lines = [list(range(len(ws)))]
    if total > MAXW and len(ws) > 1:
        best = None
        for cut in range(1, len(ws)):
            a = sum(widths[:cut]) + gap * (cut - 1); b = sum(widths[cut:]) + gap * (len(ws) - cut - 1)
            if best is None or max(a, b) < best[0]:
                best = (max(a, b), cut)
        lines = [list(range(best[1])), list(range(best[1], len(ws)))]
    lh = 128 if not hook else 200
    y0 = (HOOK_Y if hook else CAP_Y) - (len(lines) - 1) * lh / 2
    for li, line in enumerate(lines):
        lw = sum(widths[j] for j in line) + gap * (len(line) - 1)
        x = W / 2 + lw / 2  # start at the right edge (RTL)
        for j in line:
            k = ws[j]
            w, s, e, st = WORDS[k]
            cx = x - widths[j] / 2
            x -= widths[j] + gap
            if t < s:
                continue  # never show a word before it is spoken
            u = t - s
            active = s <= t < e
            size, col, glow = word_style(k, active)
            im = text_rgba(w, size, col, glow=glow)
            sc = 0.72 + 0.28 * pop(u, 0.2)
            if hook:
                sc = 1.45 - 0.45 * eo(u / 0.18)
            al = clamp(u / 0.06)
            yo = (1 - eo(u / 0.16)) * 18
            core = im.info['core']
            cy = y0 + li * lh + yo + (im.size[1] / 2 - (core[1] + core[3] / 2))
            if st == 'r' and u < 0.9:  # echo trail on shocking words
                for g in (1, 2):
                    gu = clamp((u - 0.05 * g) / 0.9)
                    paste(layer, im, cx, cy, sc * (1 + 0.45 * gu * g / 2), (1 - gu) * 0.35, 0)
            paste(layer, im, cx, cy, sc, al)


# ---------------------------------------------------------------- plate processing
def zoom(img, s, cx=W / 2, cy=H / 2, dx=0.0, dy=0.0):
    if abs(s - 1) < 1e-4 and not dx and not dy:
        return img
    M = np.float32([[s, 0, (1 - s) * cx + dx], [0, s, (1 - s) * cy + dy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


def grade_broll(f, sat=1.12, con=1.08, tint=(0.97, 1.0, 1.05), lift=0.0):
    g = f.mean(axis=2, keepdims=True)
    f = g + (f - g) * sat
    f = (f - 0.5) * con + 0.5 + lift
    return np.clip(f * np.array(tint, np.float32), 0, 1)


def dark_bg(f, amt=0.35, blur=9, tint=(0.75, 0.9, 1.2), desat=0.6):
    f = cv2.GaussianBlur(f, (0, 0), blur)
    g = f.mean(axis=2, keepdims=True)
    f = g + (f - g) * (1 - desat)
    return np.clip(f * amt * np.array(tint, np.float32), 0, 1)


def sepia(f, amt=0.5):
    g = f.mean(axis=2, keepdims=True)
    s = np.concatenate([g * 1.07, g * 0.92, g * 0.72], axis=2)
    return np.clip(s * amt, 0, 1)


def hblur(f, L):
    L = int(L)
    if L < 3:
        return f
    return cv2.blur(f, (L, 1))


def grain(f, t, amt):
    g = GRAIN[int(t * FPS) % len(GRAIN)]
    return np.clip(f + g[..., None] * amt, 0, 1)


A_CENTER = (530, 820)


def plate(t, base):
    """Apply per-segment grade + camera move to the base frame (float32 0..1)."""
    i, (t0, t1, src, sin, kind) = seg_at(t)
    u = t - t0; d = t1 - t0; p = u / d
    f = base
    if kind.startswith('A'):
        s = 1.0 + 0.035 * eio(p)
        if kind == 'A_DARK':
            # punch-in on "ماتت" then settle; slow creep elsewhere
            if 5.21 <= t < 6.92:
                s = 1.085 - 0.02 * eio((t - 5.21) / 1.7)
            elif t >= 8.16:
                s = 1.0 + 0.03 * eio((t - 8.16) / 1.94)
        if kind == 'A' and 16.80 <= t < 18.64:
            s = 1.0 + 0.06 * eio((t - 16.8) / 1.84)
        if kind == 'A_CTA':
            s = 1.0 + 0.045 * eio(p)
        f = zoom(f, s, *A_CENTER)
        if kind == 'A_DARK':  # investigative mood: edge darkening that breathes with the heartbeat
            beat = math.exp(-((t - 4.3) % 0.83) * 7)
            f = f * (1 - VIG3 * (0.55 + 0.12 * beat))
        elif kind == 'A_DROP':
            f = f * (1 - VIG3 * 0.45)
        else:
            f = f * (1 - VIG3 * 0.18)
        return f
    if kind in ('B', 'B_HOOK'):
        f = grain(grade_broll(zoom(f, 1.06 + 0.08 * eio(p))), t, 0.022)
        return f * (1 - VIG3 * 0.35)
    if kind == 'B_DARK':
        f = grade_broll(zoom(f, 1.12 + 0.06 * p), sat=0.55, con=1.15, tint=(0.82, 0.92, 1.12), lift=-0.08)
        return grain(f * (1 - VIG3 * 0.6), t, 0.03)
    if kind == 'B_TIGHT':
        f = grain(grade_broll(zoom(f, 1.42 + 0.06 * eio(p), 540, 860)), t, 0.022)
        return f * (1 - VIG3 * 0.3)
    if kind == 'B_WIDE':
        f = grain(grade_broll(zoom(f, 1.32 - 0.30 * eo(p), 540, 900), sat=1.15), t, 0.02)
        return f * (1 - VIG3 * 0.35)
    if kind == 'G_2006':
        return grain(sepia(cv2.GaussianBlur(zoom(f, 1.15 + 0.05 * p), (0, 0), 5), 0.42) * (1 - VIG3 * 0.7), t, 0.045)
    if kind in ('G_YEARS', 'G_TEN', 'G_VS', 'G_DATE'):
        return grain(dark_bg(zoom(f, 1.1 + 0.05 * p), 0.32 if kind != 'G_VS' else 0.42) * (1 - VIG3 * 0.6), t, 0.03)
    # pure graphics plates
    bg = BG_NAVY if kind == 'G_LOGO' else BG_DEEP
    return grain(bg.copy(), t, 0.03)


# ---------------------------------------------------------------- motion graphics
def gfx(layer, t, d):
    i, (t0, t1, src, sin, kind) = seg_at(t)
    u = t - t0

    if kind == 'G_2006':
        # horizontal timeline gliding to 2006
        cy = 760
        pan = 2000 + 6 * eo(u / 0.45)  # year at centre
        d.line([(0, cy), (W, cy)], fill=(200, 215, 235, 120), width=3)
        for yr in range(1994, 2020):
            x = W / 2 + (yr - pan) * 190
            if -100 < x < W + 100:
                big = yr == 2006
                d.line([(x, cy - (26 if big else 14)), (x, cy + (26 if big else 14))], fill=(220, 230, 245, 200), width=3)
                if not big:
                    im = text_rgba(str(yr), 54, (170, 185, 205), F_EN, shadow=False)
                    paste(layer, im, x, cy + 70, 1, 0.55)
        if t >= 11.88:
            v = t - 11.88
            im = text_rgba('2006', 290, WHITE, F_EN, glow=BLUE)
            paste(layer, im, W / 2 + (math.sin(v * 60) * 10 * math.exp(-v * 9)), cy - 210, 1.5 - 0.5 * eo(v / 0.16), clamp(v / 0.05))
            r = 16 + 10 * abs(math.sin(v * 5))
            d.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], fill=BLUE + (255,))
            d.ellipse([W / 2 - r - 14, cy - r - 14, W / 2 + r + 14, cy + r + 14], outline=BLUE + (140,), width=3)
        if t >= 12.18:  # case-file kicker
            v = t - 12.18
            k = text_rgba('ملف الفكرة الأولى', 50, SKY, wght=700)
            paste(layer, k, W / 2, cy + 175, 1, clamp(v / 0.2))
            wl = 300 * eo(v / 0.4)
            d.line([(W / 2 - wl, cy + 225), (W / 2 + wl, cy + 225)], fill=BLUE + (200,), width=3)

    elif kind == 'G_BURN':
        v = u
        card = PAPER.copy()
        bp = clamp((t - 19.62) / 1.15)  # burns from "الفكرة"
        if bp > 0:
            arr = np.asarray(card).astype(np.float32)
            fld = BURN_FIELD
            burnt = fld < bp * 1.05
            edge = (fld >= bp * 1.05) & (fld < bp * 1.05 + 0.06)
            char = (fld >= bp * 1.05 + 0.06) & (fld < bp * 1.05 + 0.13)
            arr[..., :3][char] *= 0.45
            arr[..., :3][edge] = np.array([255, 140, 40]) * (0.7 + 0.3 * rng.random((edge.sum(), 1)))
            arr[..., 3][burnt] = 0
            card = Image.fromarray(arr.astype(np.uint8), 'RGBA')
            # embers drifting up
            for k in range(40):
                ph = (k * 0.137 + v * 0.6) % 1.0
                ex = W / 2 - 400 + (k * 97) % 800 + math.sin(v * 3 + k) * 20
                ey = 1040 - ph * 700 * bp - 40
                rr = 2 + (k % 3)
                d.ellipse([ex - rr, ey - rr, ex + rr, ey + rr], fill=(255, 150 + (k * 13) % 80, 60, int(220 * (1 - ph) * min(1, bp * 3))))
        sc = 1.12 - 0.12 * eo(v / 0.3)
        sh = Image.new('RGBA', (card.size[0] + 80, card.size[1] + 80), (0, 0, 0, 0))
        sh.paste((0, 0, 0, 150), (40, 40, 40 + card.size[0], 40 + card.size[1]))
        sh.putalpha(Image.fromarray((np.asarray(sh.getchannel('A')) * (np.asarray(padded(card, 40).getchannel('A')) > 0)).astype(np.uint8)))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        paste(layer, sh, W / 2 + 10, 790 + 18, sc, clamp(v / 0.08), -3)
        paste(layer, card, W / 2, 790, sc, clamp(v / 0.08), -3)

    elif kind == 'G_LOGO':
        v = u
        # rotating light rays
        rays = Image.new('RGBA', (W, H), (0, 0, 0, 0)); rd = ImageDraw.Draw(rays)
        cx, cy = W / 2, 780
        for k in range(14):
            a0 = math.radians(k * 360 / 14 + v * 14)
            rd.polygon([(cx, cy), (cx + 1600 * math.cos(a0 - 0.05), cy + 1600 * math.sin(a0 - 0.05)),
                        (cx + 1600 * math.cos(a0 + 0.05), cy + 1600 * math.sin(a0 + 0.05))], fill=BLUE + (26,))
        rays = rays.filter(ImageFilter.GaussianBlur(10))
        layer.alpha_composite(rays)
        sc = 0.82 + 0.18 * eo(v / 0.6)
        pulse = math.exp(-max(0, t - 21.98) * 4) if t >= 21.98 else 0
        paste(layer, LOGO_BIG_G, cx, cy, sc * (1 + 0.05 * pulse), clamp(v / 0.3) * (0.55 + 0.45 * pulse))
        paste(layer, LOGO_BIG, cx, cy, sc * (1 + 0.05 * pulse), clamp(v / 0.25))
        for k in range(36):  # dust motes
            ph = (k * 0.173 + v * 0.18) % 1
            px = (k * 211) % W; py = H * 0.85 - ph * H * 0.7
            d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(180, 220, 255, int(120 * math.sin(ph * math.pi))))

    elif kind == 'G_YEARS':
        v = u
        years = list(range(2007, 2013))
        step = 0.26
        pos = clamp(v / step, 0, len(years) - 1 + 0.0)
        idx = int(pos); fr = pos - idx
        cy = 760
        for j, yr in enumerate(years):
            off = (j - pos) * 330
            if abs(off) < 700:
                a = clamp(1 - abs(off) / 420)
                im = text_rgba(str(yr), 300, WHITE if abs(off) < 120 else (150, 170, 200), F_EN, glow=BLUE if abs(off) < 120 else None)
                paste(layer, im, W / 2, cy + off, 1 - min(0.35, abs(off) / 900), a * (1 - clamp((v - 1.75) / 0.25)))
        # progress bar 2006 -> ?
        bw = 640 * eo(v / 1.7)
        d.rounded_rectangle([W / 2 - 320, cy + 290, W / 2 - 320 + bw, cy + 302], radius=6, fill=BLUE + (230,))
        d.rounded_rectangle([W / 2 - 320, cy + 290, W / 2 + 320, cy + 302], radius=6, outline=(255, 255, 255, 90), width=2)
        k = text_rgba('2006', 40, (170, 185, 205), F_EN, shadow=False); paste(layer, k, W / 2 - 360, cy + 296, 1, 0.8)

    elif kind == 'G_TEN':
        v = u
        big = text_rgba('10', 760, BLUE, F_EN, shadow=False)
        paste(layer, big, W / 2, 760, 1.0 + 0.04 * v, 0.10 * clamp(v / 0.3))
        for k in range(10):
            row, col = divmod(k, 5)
            x = W / 2 + (2 - col) * 170  # right to left
            y = 640 + row * 290
            on = t >= 24.64 + k * 0.075
            a = 1.0 if on else 0.18
            if on:
                vv = t - (24.64 + k * 0.075)
                paste(layer, FIG_G, x, y, 1 + 0.15 * math.exp(-vv * 6), 0.9)
                paste(layer, FIG, x, y, 1 + 0.08 * math.exp(-vv * 10), 1.0)
            else:
                paste(layer, FIG, x, y, 1, 0.15)

    elif kind == 'G_DOC':
        v = u
        doc = DOC.copy(); dd = ImageDraw.Draw(doc)
        hdr = text_rgba('قانون المجموعة', 70, (14, 28, 52), shadow=False)
        doc.alpha_composite(hdr, ((780 - hdr.size[0]) // 2, 60))
        dd.line([(80, 190), (700, 190)], fill=(14, 28, 52), width=4)
        nlines = 9
        for li in range(nlines):
            st = 0.15 + li * 0.13
            pr = clamp((v - st) / 0.12)
            if pr <= 0:
                continue
            y = 240 + li * 74
            full = 620 - (li * 73) % 220
            x1 = 700; x0 = 700 - full * pr
            dd.rounded_rectangle([x0, y, x1, y + 34], radius=6, fill=(18, 18, 22))
            dd.ellipse([726 - 10, y + 7, 726 + 10, y + 27], fill=(14, 28, 52))
        if t >= 29.56:  # stamp on "الخاص"
            vv = t - 29.56
            stamp = Image.new('RGBA', (360, 150), (0, 0, 0, 0)); sd = ImageDraw.Draw(stamp)
            sd.rounded_rectangle([6, 6, 354, 144], radius=18, outline=(200, 30, 40, 230), width=10)
            tx = text_rgba('خاص', 90, (200, 30, 40), shadow=False)
            stamp.alpha_composite(tx, ((360 - tx.size[0]) // 2, (150 - tx.size[1]) // 2))
            stamp = stamp.rotate(14, Image.BICUBIC, expand=True)
            doc.alpha_composite(stamp.resize((int(stamp.size[0] * (1.6 - 0.6 * eo(vv / 0.12))), int(stamp.size[1] * (1.6 - 0.6 * eo(vv / 0.12))))),
                                (int(390 - stamp.size[0] * (1.6 - 0.6 * eo(vv / 0.12)) / 2), int(800 - stamp.size[1] * (1.6 - 0.6 * eo(vv / 0.12)) / 2)))
        paste(layer, doc, W / 2, 760 + 40 * (1 - eo(v / 0.3)), 0.92 + 0.02 * v, clamp(v / 0.12), 2)

    elif kind == 'G_DATE':
        v = u
        if t < 33.40:  # pages flicking before the reveal
            n = int(v * 18)
            im = text_rgba(str((n * 7) % 31 + 1), 460, (90, 110, 140), F_EN, shadow=False)
            paste(layer, im, W / 2, 520, 1, 0.35)
        else:
            vv = t - 33.40
            im = text_rgba('22', 460, WHITE, F_EN, glow=BLUE)
            paste(layer, im, W / 2 + math.sin(vv * 70) * 12 * math.exp(-vv * 10), 520, 1.4 - 0.4 * eo(vv / 0.15), clamp(vv / 0.04))
        if t >= 33.72:
            vv = t - 33.72
            im = text_rgba('OCTOBER', 120, SKY, F_EN, track=22)
            paste(layer, im, W / 2 + 220 * (1 - eo(vv / 0.3)), 815, 1, clamp(vv / 0.12))
            wl = 330 * eo(vv / 0.35)
            d.line([(W / 2 - wl, 900), (W / 2 + wl, 900)], fill=BLUE + (220,), width=4)
        if t >= 34.48:
            vv = t - 34.48
            im = text_rgba('2013', 270, BLUE, F_EN, glow=BLUE)
            paste(layer, im, W / 2, 1035, 1.5 - 0.5 * eo(vv / 0.15), clamp(vv / 0.04))

    elif kind == 'G_VS':
        v = u
        cy = 720
        xr, xl = 790, 290
        ein = eo(v / 0.35)
        paste(layer, LOGO_MID_G, xr + 300 * (1 - ein), cy, 1, 0.7 * ein)
        paste(layer, LOGO_MID, xr + 300 * (1 - ein), cy, 1, ein)
        paste(layer, QAD_G, xl - 300 * (1 - ein), cy, 1, 0.55 * ein)
        paste(layer, QAD, xl - 300 * (1 - ein), cy, 1, ein)
        vs = text_rgba('VS', 170, WHITE, F_EN, glow=BLUE)
        paste(layer, vs, W / 2, cy, 1.6 - 0.6 * eo((v - 0.05) / 0.18), clamp((v - 0.05) / 0.06))
        if t >= 36.78:
            vv = t - 36.78
            n = text_rgba('الفيصلي', 60, WHITE)
            paste(layer, n, xr, cy + 230, 1, clamp(vv / 0.12))
        if t >= 37.40:
            vv = t - 37.40
            n = text_rgba('القادسية', 60, QYELLOW)
            paste(layer, n, xl, cy + 230, 1, clamp(vv / 0.12))
        lab = text_rgba('AFC CUP 2013  ·  SEMI-FINAL', 44, (200, 215, 235), F_EN, shadow=False, track=4)
        paste(layer, lab, W / 2, 400, 1, clamp((v - 0.4) / 0.3))
        wl = 330 * eo((v - 0.4) / 0.5)
        d.line([(W / 2 - wl, 445), (W / 2 + wl, 445)], fill=BLUE + (200,), width=3)

    elif kind == 'B_TIGHT':
        tag = text_rgba('لقطة حديثة من مدرج الفيصلي', 38, (235, 240, 250), wght=600)
        paste(layer, tag, W - 120 - tag.size[0] / 2, 300, 1, clamp(u / 0.2))
        d.rectangle([W - 112, 280, W - 104, 320], fill=BLUE + (255,))

    elif kind == 'B_WIDE':
        cy = 520
        if t >= 46.62 and t < 47.67:
            im = text_rgba('10', 260, WHITE, F_EN, glow=BLUE)
            paste(layer, im, W / 2, cy, 1, clamp((t - 46.62) / 0.06))
        elif 47.67 <= t < 47.90:
            n = int(10 + (1000 - 10) * ((t - 47.67) / 0.23) ** 2)
            im = text_rgba(str(n), 260, WHITE, F_EN)
            paste(layer, im, W / 2, cy, 1, 1)
        elif t >= 47.90:
            vv = t - 47.90
            im = text_rgba('+1000', 260, BLUE, F_EN, glow=BLUE)
            paste(layer, im, W / 2 + math.sin(vv * 70) * 10 * math.exp(-vv * 9), cy, 1.35 - 0.35 * eo(vv / 0.15), 1)

    elif kind == 'A_CTA':
        v = u
        cy = 330
        ein = eo((v - 0.1) / 0.35)
        if ein > 0:
            box = Image.new('RGBA', (520, 150), (0, 0, 0, 0)); bd = ImageDraw.Draw(box)
            bd.rounded_rectangle([4, 4, 516, 146], radius=26, outline=BLUE + (255,), width=6)
            bd.rounded_rectangle([14, 14, 506, 136], radius=20, fill=(4, 12, 28, 150))
            tx = text_rgba('PART 2', 96, WHITE, F_EN, shadow=False, track=6)
            box.alpha_composite(tx, (int((520 - tx.size[0]) / 2) + 40, int((150 - tx.size[1]) / 2)))
            box.alpha_composite(LOGO_SM.resize((100, int(100 * LOGO_SM.size[1] / LOGO_SM.size[0]))), (34, 25))
            pulse = math.exp(-max(0, t - 50.18) * 5) if t >= 50.18 else 0
            paste(layer, glow_of(padded(box, 40), BLUE, 22, 1.2 + pulse), W / 2, cy, 1 + 0.06 * pulse, ein * (0.4 + 0.6 * pulse))
            paste(layer, box, W / 2, cy + 40 * (1 - ein), 1 + 0.06 * pulse, ein)


# ---------------------------------------------------------------- frame
def render_frame(t, base_u8):
    f = base_u8.astype(np.float32) / 255.0
    f = plate(t, f)
    # whip transitions: directional blur across the cut
    for c in WHIP_CUTS:
        dt = t - c
        if -0.07 <= dt < 0.14:
            k = 1 - abs(dt) / (0.07 if dt < 0 else 0.14)
            f = hblur(f, 3 + 90 * k ** 1.5)
            f = zoom(f, 1 + 0.05 * k)
    # flash cuts
    fl = 0.0
    for c in FLASH_CUTS:
        dt = t - c
        if 0 <= dt < 0.35:
            fl = max(fl, math.exp(-dt * 11))
    # emphasis flashes on big reveals
    for c, s in ((5.21, 0.35), (11.88, 0.5), (34.48, 0.7), (41.16, 0.4), (47.90, 0.6), (50.94, 0.3)):
        dt = t - c
        if 0 <= dt < 0.3:
            fl = max(fl, s * math.exp(-dt * 13))
    if fl > 0:
        f = f + (1 - f) * fl
    frame = Image.fromarray((np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)).convert('RGBA')
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    gfx(layer, t, d)
    draw_captions(layer, t)
    frame.alpha_composite(layer)
    return np.asarray(frame.convert('RGB'))


def clean_plate(t, base_u8):
    return (np.clip(plate(t, base_u8.astype(np.float32) / 255.0), 0, 1) * 255).astype(np.uint8)


def snapshot(t, base_u8, cache):
    """42.44-43.62: freeze the 'first time on the stands' frame as a photo print."""
    if 'img' not in cache:
        cache['img'] = base_u8.copy()
    return cache['img']


def run(f0, f1, out):
    reader = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{f0 / FPS:.4f}', '-i', f'{WORK}/base.mp4', '-frames:v', str(f1 - f0),
                               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    writer = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                               '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-pix_fmt', 'yuv420p',
                               '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], stdin=subprocess.PIPE)
    snap = {}
    for fi in range(f0, f1):
        raw = reader.stdout.read(W * H * 3)
        assert len(raw) == W * H * 3, fi
        base = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
        t = fi / FPS
        if 42.44 <= t < 43.62:
            base = snapshot(t, base, snap)
            img = photo_print(clean_plate(42.43, base), t - 42.44)
        else:
            img = render_frame(t, base)
        writer.stdin.write(np.ascontiguousarray(img).tobytes())
    writer.stdin.close(); writer.wait(); reader.wait()


def photo_print(img, v):
    """Shrink the frozen frame into a white-bordered print over a darkened copy."""
    src = img.astype(np.float32) / 255
    bg = dark_bg(src, 0.35)
    s = 1 - 0.22 * eo(v / 0.25)
    pw, ph = int(W * s * 0.86), int(H * s * 0.70)
    crop = cv2.resize(src[int(H * 0.12):int(H * 0.12) + int(H * 0.70 * 1.0), int(W * 0.07):int(W * 0.07) + int(W * 0.86)], (pw, ph))
    border = 22
    card = np.ones((ph + 2 * border, pw + 2 * border + 0, 3), np.float32) * 0.96
    card[border:border + ph, border:border + pw] = crop
    ang = -3 * eo(v / 0.25)
    M = cv2.getRotationMatrix2D((card.shape[1] / 2, card.shape[0] / 2), ang, 1)
    card_r = cv2.warpAffine(card, M, (card.shape[1], card.shape[0]), borderValue=(0, 0, 0))
    mask = cv2.warpAffine(np.ones(card.shape[:2], np.float32), M, (card.shape[1], card.shape[0]))
    y0 = int(H * 0.36 - card.shape[0] / 2); x0 = int(W / 2 - card.shape[1] / 2)
    out = bg.copy()
    sl = out[y0:y0 + card.shape[0], x0:x0 + card.shape[1]]
    m = mask[..., None]
    sl[:] = sl * (1 - m) + card_r * m
    fl = math.exp(-v * 12) if v < 0.3 else 0
    out = out + (1 - out) * fl
    # re-draw captions on top of the print
    o = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    draw_captions(layer, 42.44 + v)
    tag = text_rgba('لقطة حديثة من مدرج الفيصلي', 38, (235, 240, 250), wght=600)
    paste(layer, tag, W - 120 - tag.size[0] / 2, 300, 1, 1)
    ImageDraw.Draw(layer).rectangle([W - 112, 280, W - 104, 320], fill=BLUE + (255,))
    o.alpha_composite(layer)
    return np.asarray(o.convert('RGB'))


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'stills':  # quick look frames
        times = [float(x) for x in sys.argv[2:]]
        os.makedirs(f'{WORK}/stills', exist_ok=True)
        for t in times:
            fi = round(t * FPS)
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{fi / FPS:.4f}', '-i', f'{WORK}/base.mp4', '-frames:v', '1',
                                  '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
            base = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
            if 42.44 <= t < 43.62:
                img = photo_print(clean_plate(42.43, base), t - 42.44)
            else:
                img = render_frame(t, base)
            Image.fromarray(img).save(f'{WORK}/stills/{t:06.2f}.jpg', quality=88)
        print('stills ok')
    else:
        f0, f1 = int(sys.argv[2]), int(sys.argv[3])
        run(f0, f1, sys.argv[4])
