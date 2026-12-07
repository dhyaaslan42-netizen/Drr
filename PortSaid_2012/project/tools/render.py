"""Main overlay compositor. Original frames are never cropped/scaled/re-timed: every graphic is
alpha-composited on top. Usage: python render.py START_FRAME END_FRAME OUT.mp4   (or 'still T')"""
import sys, os, json, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from functools import lru_cache
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import textfx as T
import recon
from timeline import *   # noqa: F401,F403  (events, constants)

ROOT = os.path.join(HERE, "..")
W, H, FPS = 1080, 1920, 30
CAP = json.load(open(os.path.join(ROOT, "captions.json")))


# ------------------------------------------------------------------ photos
@lru_cache(None)
def load_photo(name, maxw):
    im = Image.open(os.path.join(ROOT, "assets", name)).convert("RGB")
    s = min(1.0, (maxw * 1.25) / im.width)
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS) if s < 1 else im


def kenburns(name, w, h, p, zoom=(1.0, 1.10), pan=(0, 0, 0, 0), focus=(0.5, 0.5)):
    src = load_photo(name, w)
    z = zoom[0] + (zoom[1] - zoom[0]) * T.ease_io(p)
    ar = w / h
    cw = min(src.width, src.height * ar) / z; ch = cw / ar
    fx = focus[0] + (pan[2] - pan[0]) * p + pan[0]; fy = focus[1] + (pan[3] - pan[1]) * p + pan[1]
    x0 = min(max(0, fx * src.width - cw / 2), src.width - cw); y0 = min(max(0, fy * src.height - ch / 2), src.height - ch)
    return src.resize((w, h), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


@lru_cache(64)
def card_frame(w, h, border=10):
    sh = Image.new("RGBA", (w + 2 * border + 80, h + 2 * border + 80))
    ImageDraw.Draw(sh).rectangle([40, 52, 40 + w + 2 * border, 52 + h + 2 * border], fill=(0, 0, 0, 170))
    return sh.filter(ImageFilter.GaussianBlur(16))


def photo_card(canvas, ev, t):
    """ev: dict(img, t0, t1, cx, cy, w, h, rot, credit, label, zoom, focus)"""
    t0, t1 = ev["t0"], ev["t1"]
    if not (t0 <= t < t1 + 0.35): return
    p = (t - t0) / (t1 - t0)
    w, h, b = ev["w"], ev["h"], 10
    inn = T.back_out((t - t0) / 0.38); out = 1 - T.ease_io((t - t1) / 0.3) if t > t1 else 1
    ph = kenburns(ev["img"], w, h, min(p, 1), ev.get("zoom", (1.0, 1.12)), focus=ev.get("focus", (0.5, 0.5)))
    c = card_frame(w, h, b).copy()
    c.paste((245, 245, 240), (40, 40, 40 + w + 2 * b, 40 + h + 2 * b))
    c.paste(ph, (40 + b, 40 + b))
    # shutter flash
    fl = 1 - (t - t0) / 0.18
    if fl > 0:
        c.alpha_composite(Image.new("RGBA", (w, h), (255, 255, 255, int(230 * fl))), (40 + b, 40 + b))
    if ev.get("credit"):
        cr = T.text_img(ev["credit"], 20, (235, 235, 235), weight="SemiBold", pad=4)
        bg = Image.new("RGBA", (cr.width + 12, cr.height + 4), (0, 0, 0, 150)); bg.alpha_composite(cr, (6, 2))
        c.alpha_composite(bg, (40 + b + w - bg.width - 6, 40 + b + h - bg.height - 6))
    if ev.get("label"):
        lb = T.pill(ev["label"], 34, T.WHITE, (200, 20, 35, 240), "ExtraBold")
        lp = T.ease_out((t - t0 - 0.25) / 0.3)
        if lp > 0:
            x = int(40 + b + w - lb.width + 20 - (1 - lp) * 60)
            c.alpha_composite(T.with_alpha(lb, lp), (min(max(0, x), c.width - lb.width), 40 + h + 2 * b - lb.height // 2 - 4))
    s = (0.85 + 0.15 * inn) * (0.92 + 0.08 * out)
    rot = ev.get("rot", 0) * (1 - 0.6 * min(1, p))
    img = c.rotate(rot, Image.BICUBIC, expand=True)
    T.paste_c(canvas, T.scaled(img, s), ev["cx"] + (1 - min(1, inn)) * ev.get("slide", 0), ev["cy"], alpha=min(1, (t - t0) / 0.12) * out)


# ------------------------------------------------------------------ captions
RED_W = {"٧٢", "٧٤", "قتيل", "مسكّرة", "حرب", "التدافع", "انلغى", "انضربت", "اندعس", "يهربوا"}
YEL_W = {"بورسعيد", "٢٠١٢", "فبراير", "١٢٠٠", "١٣ ألف", "٣–١", "الأهلي", "الأهلي،", "المصري", "تريكة", "وأبو",
         "المخارج", "الأبواب", "والأمن", "أكبر؟", "مصراوي", "أهلاوي", "الآلاف", "البواب؟", "سكّر", "يحتفلوا…", "١", "مباراة…"}
CAP_Y = 985
SUPPRESS = [(63.70, 66.05)]          # big quote typography replaces captions here


def chunks(line, maxw=4):
    ws = line["words"]; n = len(ws)
    if n <= maxw: return [ws]
    k = math.ceil(n / maxw); size = math.ceil(n / k)
    return [ws[i:i + size] for i in range(0, n, size)]


def captions(canvas, t):
    if any(a <= t < b for a, b in SUPPRESS): return
    for li, line in enumerate(CAP):
        nxt = CAP[li + 1]["start"] if li + 1 < len(CAP) else 999
        end = min(line["end"] + 0.35, nxt)
        if not (line["start"] <= t < end): continue
        chs = chunks(line)
        for ci, ch in enumerate(chs):
            c_end = chs[ci + 1][0][1] if ci + 1 < len(chs) else end
            if not (ch[0][1] <= t < c_end): continue
            ims = []
            for w, s, e in ch:
                col = T.RED if w in RED_W else (T.YELLOW if w in YEL_W else T.WHITE)
                ims.append((T.text_img(w, 84, col, "Black", stroke=7, shadow=6), s, e, w))
            gap = 18; total = sum(i[0].width for i in ims) + gap * (len(ims) - 1)
            scale = min(1.0, 1010 / total)
            x = 540 + total * scale / 2          # RTL: first word on the right
            for im, s, e, w in ims:
                ww = im.width * scale
                if t >= s + 0.03:
                    k = (t - s - 0.03) / 0.13
                    pop = 1.0 + 0.22 * (1 - T.ease_out(k))
                    a = min(1, k * 2.5)
                    T.paste_c(canvas, T.scaled(im, scale * pop), x - ww / 2, CAP_Y, alpha=a)
                x -= ww + gap * scale


# ------------------------------------------------------------------ generic animated text
def kinetic(canvas, ev, t):
    t0, t1 = ev["t0"], ev["t1"]
    if not (t0 <= t < t1 + 0.3): return
    im = T.text_img(ev["text"], ev.get("size", 120), ev.get("col", T.WHITE), ev.get("weight", "Black"),
                    stroke=ev.get("stroke", 8), shadow=8)
    if ev.get("glow"): im = T.glow(T.pad_canvas(im, 30), 22, ev["glow"], 1.4)
    k = (t - t0); style = ev.get("style", "pop")
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    cx, cy = ev["cx"], ev["cy"]
    if style == "pop":
        s = 0.6 + 0.4 * T.back_out(k / 0.3); a = min(1, k / 0.1)
    elif style == "slam":
        s = 1 + 1.6 * (1 - T.ease_out(k / 0.18)); a = min(1, k / 0.06)
    elif style == "rise":
        s = 1; a = min(1, k / 0.25); cy += 40 * (1 - T.ease_out(k / 0.4))
    elif style == "type":
        n = max(1, int(len(ev["text"]) * min(1, k / ev.get("tdur", 0.6))))
        im = T.text_img(ev["text"][:n], ev.get("size", 120), ev.get("col", T.WHITE), ev.get("weight", "Black"), stroke=ev.get("stroke", 8), shadow=8)
        s = 1; a = 1
    else:
        s = 1; a = min(1, k / 0.2)
    if ev.get("shake") and k < 0.35:
        cx += math.sin(k * 90) * 14 * (1 - k / 0.35); cy += math.cos(k * 70) * 10 * (1 - k / 0.35)
    if ev.get("box"):
        bx = Image.new("RGBA", (im.width + 50, im.height + 16), ev["box"]); bx.alpha_composite(im, (25, 8)); im = bx
    T.paste_c(canvas, T.scaled(im, s), cx, cy, alpha=a * out)


def counter(canvas, ev, t):
    t0, t1 = ev["t0"], ev["t1"]
    if not (t0 <= t < t1 + 0.3): return
    k = T.ease_out((t - t0) / ev.get("dur", 0.7)); v = int(round(ev["to"] * k))
    s = "".join("٠١٢٣٤٥٦٧٨٩"[int(c)] for c in str(v))
    im = T.glow(T.pad_canvas(T.text_img(s, ev.get("size", 260), T.RED, "Black", stroke=10, shadow=10), 40), 30, (255, 0, 20), 1.6)
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    sc = 1 + 0.35 * (1 - T.ease_out((t - t0 - ev.get("dur", 0.7)) / 0.25)) if t - t0 > ev.get("dur", 0.7) else 1
    T.paste_c(canvas, T.scaled(im, sc), ev["cx"], ev["cy"], alpha=min(1, (t - t0) / 0.1) * out)
    st = ev.get("sub_t", t0 + 0.5)
    if ev.get("sub") and t >= st:
        sub = T.text_img(ev["sub"], 72, T.WHITE, "Black", stroke=6, shadow=6)
        T.paste_c(canvas, T.scaled(sub, 1 + 0.2 * (1 - T.ease_out((t - st) / 0.15))), ev["cx"], ev["cy"] + 180, alpha=min(1, (t - st) / 0.1) * out)


# ------------------------------------------------------------------ special graphics
def egypt_map(canvas, t, t0=24.95, t1=26.02):
    if not (t0 <= t < t1 + 0.3): return
    w = 760; src = Image.open(os.path.join(ROOT, "assets", "egypt_map_north.jpg")).convert("RGB")
    p = T.ease_io((t - t0) / (t1 - t0))
    # zoom from whole north Egypt into Port Said (241,43 on source)
    z = 1 + 1.6 * p; cw = src.width / z; ch = cw * 0.72
    fx = 180 + (241 - 180) * p; fy = 390 + (243 - 390) * p
    x0 = min(max(0, fx - cw / 2), src.width - cw); y0 = min(max(0, fy - ch / 2), src.height - ch)
    pad = Image.new("RGB", (src.width, src.height + 200), (196, 230, 244)); pad.paste(src, (0, 200))
    y0 = min(max(0, fy - ch / 2), pad.height - ch)
    m = pad.resize((w, int(w * 0.72)), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)).convert("RGBA")
    d = ImageDraw.Draw(m)
    px, py = (241 - x0) / cw * w, (243 - y0) / ch * (w * 0.72)
    for rr0 in (0, 0.5):
        ph_ = ((t * 1.6 + rr0) % 1.0); r = 18 + 70 * ph_
        d.ellipse([px - r, py - r, px + r, py + r], outline=(235, 30, 45, int(255 * (1 - ph_))), width=6)
    d.ellipse([px - 16, py - 16, px + 16, py + 16], fill=(235, 30, 45), outline=(255, 255, 255), width=4)
    cr = T.text_img("Wikimedia Commons", 18, (40, 40, 40), "SemiBold", pad=3); m.alpha_composite(cr, (8, m.height - cr.height - 6))
    fr = Image.new("RGBA", (m.width + 16, m.height + 16), (0, 229, 255, 255)); fr.alpha_composite(m, (8, 8))
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    T.paste_c(canvas, T.scaled(fr, 0.9 + 0.1 * T.back_out((t - t0) / 0.3)), 540, 1450, alpha=min(1, (t - t0) / 0.12) * out)


def matchup(canvas, t, t0=27.15, t1=29.0):
    if not (t0 <= t < t1 + 0.25): return
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    k = T.ease_out((t - t0) / 0.35)
    g = T.pill("المصري", 72, T.WHITE, (16, 120, 60, 245)); r = T.pill("الأهلي", 72, T.WHITE, (200, 20, 35, 245))
    # Arabic reading order: Masry (right) vs Ahly (left)
    T.paste_c(canvas, g, 540 + 250 + (1 - k) * 400, 1450, alpha=out)
    if t >= 28.08:
        k2 = T.ease_out((t - 28.08) / 0.35)
        T.paste_c(canvas, r, 540 - 250 - (1 - k2) * 400, 1450, alpha=out)
    vs = T.text_img("ضد", 70, T.YELLOW, "Black", stroke=6, shadow=6)
    T.paste_c(canvas, T.scaled(vs, 0.5 + 0.5 * T.back_out((t - 27.62) / 0.3)), 540, 1450, alpha=out * min(1, max(0, (t - 27.62) / 0.1)))


def scoreboard(canvas, t, t0=35.98, t1=38.70, t_score=37.85):
    if not (t0 <= t < t1 + 0.25): return
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    bw, bh = 940, 330
    b = Image.new("RGBA", (bw, bh)); d = ImageDraw.Draw(b)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], 26, fill=(10, 12, 18, 235), outline=(255, 255, 255, 60), width=3)
    d.rectangle([bw // 2 + 160, 0, bw - 1, 10], fill=(16, 150, 70)); d.rectangle([0, 0, bw // 2 - 160, 10], fill=(220, 25, 40))
    ft = T.text_img("صافرة النهاية | ١ فبراير ٢٠١٢", 34, (200, 200, 200), "Bold"); b.alpha_composite(ft, ((bw - ft.width) // 2, 26))
    m = T.text_img("المصري", 62, T.WHITE, "Black"); a = T.text_img("الأهلي", 62, T.WHITE, "Black")
    if t >= 37.19: b.alpha_composite(m, (bw - m.width - 40, 175)); b.alpha_composite(a, (40, 175))
    if t >= t_score:
        k = (t - t_score) / 0.2
        s3 = T.scaled(T.text_img("3", 150, T.YELLOW, "Black", family="Anton.ttf"), 1 + 0.5 * (1 - T.ease_out(k)))
        s1 = T.scaled(T.text_img("1", 150, T.WHITE, "Black", family="Anton.ttf"), 1 + 0.5 * (1 - T.ease_out(k)))
        dash = T.text_img("–", 110, (180, 180, 180), "Black")
        T.paste_c(b, s3, bw // 2 + 85, 205); T.paste_c(b, dash, bw // 2, 200); T.paste_c(b, s1, bw // 2 - 85, 205)
    T.paste_c(canvas, T.scaled(b, 0.85 + 0.15 * T.back_out((t - t0) / 0.35)), 540, 1450, alpha=min(1, (t - t0) / 0.12) * out)


def recon_panel(canvas, t):
    segs = [(29.0, 35.85), (38.70, 45.40), (50.20, 61.05)]
    seg = next((s for s in segs if s[0] <= t < s[1] + 0.3), None)
    if not seg: return
    gate = T.ease_out((t - 52.6) / 0.5) if t > 52.6 else 0
    if t > 54.85: gate = 1
    police = T.ease_out((t - 55.66) / 0.4) if t > 55.66 else 0
    crush = T.ease_io((t - 57.62) / 0.6) if t > 57.62 else 0
    label = None
    if t > 52.54: label = "روايات شهود: الأبواب كانت مسكّرة"
    if t > 55.66: label = "روايات شهود: الأمن واقف… وما تدخّل"
    if t > 57.62: label = "تدافع عند المخارج"
    im, cam = recon.render(t, gate, police, crush, label)
    d = ImageDraw.Draw(im, "RGBA")
    def tag(txt, P, col, t_in, bg=(0, 0, 0, 190)):
        if t < t_in: return
        x, y = recon.anchor(P, cam); k = T.back_out((t - t_in) / 0.3)
        p = T.pill(txt, 38, col, bg, "Black")
        p = T.scaled(p, 0.6 + 0.4 * k)
        d.line([(x, y), (x, y - 70)], fill=col + (255,), width=3)
        im.alpha_composite(p, (int(min(max(0, x - p.width / 2), im.width - p.width)), int(max(0, y - 70 - p.height))))
    if t < 35.9:
        tag("١٢٠٠ أهلاوي", (recon.TX + 14, 0, 14), (255, 90, 90), 30.47)
        tag("+١٣ ألف مصراوي", (-recon.TX - 14, 0, 14), (90, 255, 150), 35.45)
    elif t < 45.5:
        if t > 41.35: tag("الآلاف على أرض الملعب", (0, 0, 2), (90, 255, 150), 41.35)
    out = 1 - T.ease_io((t - seg[1]) / 0.3) if t > seg[1] else 1
    k = T.ease_out((t - seg[0]) / 0.4)
    # glitch-in scanline effect
    if t - seg[0] < 0.25:
        a = np.array(im); sh = int(30 * (1 - (t - seg[0]) / 0.25))
        for y0 in range(0, a.shape[0], 23): a[y0:y0 + 6] = np.roll(a[y0:y0 + 6], sh * (1 if (y0 // 23) % 2 else -1), 1)
        im = Image.fromarray(a)
    T.paste_c(canvas, T.scaled(im, (0.94 + 0.06 * k) * 1.04), 540, 1452, alpha=min(1, (t - seg[0]) / 0.15) * out)


def quote(canvas, t):
    """Aboutrika quote, word-synced: هاي مش مباراة… / هاي حرب"""
    if not (63.70 <= t < 66.3): return
    out = 1 - T.ease_io((t - 66.05) / 0.25) if t > 66.05 else 1
    q = T.text_img("”", 200, T.RED, "Black")
    T.paste_c(canvas, q, 900, 860, alpha=0.9 * out)
    l1 = [("هاي", 64.22), ("مش", 64.33), ("مباراة…", 64.51)]
    x = 540 + 330
    for w, s in l1:
        im = T.text_img(w, 96, T.WHITE, "Black", stroke=7, shadow=6)
        if t >= s:
            T.paste_c(canvas, T.scaled(im, 1 + 0.25 * (1 - T.ease_out((t - s) / 0.12))), x - im.width / 2, 960, alpha=out)
        x -= im.width + 22
    if t >= 65.15:
        h2 = T.text_img("هاي", 110, T.WHITE, "Black", stroke=8, shadow=6)
        T.paste_c(canvas, T.scaled(h2, 1 + 0.25 * (1 - T.ease_out((t - 65.15) / 0.12))), 800, 1130, alpha=out)
    if t >= 65.55:
        im = T.glow(T.pad_canvas(T.text_img("حرب", 210, T.RED, "Black", stroke=10, shadow=10), 30), 26, (255, 0, 20), 1.5)
        k = (t - 65.55)
        T.paste_c(canvas, T.scaled(im, 1 + 1.2 * (1 - T.ease_out(k / 0.16))), 450 + (math.sin(k * 80) * 12 * max(0, 1 - k / 0.4)), 1130, alpha=min(1, k / 0.06) * out)
    who = T.text_img("— محمد أبو تريكة", 46, T.YELLOW, "ExtraBold", stroke=4)
    T.paste_c(canvas, who, 540, 1300, alpha=min(1, max(0, (t - 64.25) / 0.3)) * out)


def stamp(canvas, t, t0=72.90, t1=73.35):
    if not (71.39 <= t < t1 + 0.25): return
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    lab = T.text_img("الدوري المصري ٢٠١١–٢٠١٢", 58, T.WHITE, "Black", stroke=6, shadow=6)
    T.paste_c(canvas, lab, 540, 1125, alpha=min(1, (t - 71.39) / 0.2) * out)
    if t >= t0:
        st = T.text_img("أُلغي", 170, (235, 30, 45), "Black", pad=20)
        bx = Image.new("RGBA", (st.width + 60, st.height + 20)); ImageDraw.Draw(bx).rounded_rectangle([4, 4, bx.width - 5, bx.height - 5], 18, outline=(235, 30, 45), width=12)
        bx.alpha_composite(st, (30, 10)); bx = bx.rotate(-9, Image.BICUBIC, expand=True)
        k = (t - t0) / 0.14
        T.paste_c(canvas, T.scaled(bx, 1 + 1.4 * (1 - T.ease_out(k))), 540, 1470, alpha=min(1, k * 3) * out)


def versus_question(canvas, t):
    if not (74.46 <= t < 77.55): return
    out = 1 - T.ease_io((t - 77.3) / 0.25) if t > 77.3 else 1
    for txt, s, cx, col in [("المشجعين؟", 74.88, 815, T.WHITE), ("حدا أكبر؟", 76.72, 255, T.RED)]:
        if t >= s:
            im = T.text_img(txt, 82, col, "Black", stroke=8, shadow=8)
            T.paste_c(canvas, T.scaled(im, 1 + 0.3 * (1 - T.ease_out((t - s) / 0.15))), cx, 1420, alpha=out)
    if t >= 75.82:
        o = T.text_img("ولا", 58, T.YELLOW, "Black", stroke=6)
        T.paste_c(canvas, o, 540, 1540, alpha=out)
    # divider line
    d = ImageDraw.Draw(canvas)
    k = T.ease_out((t - 74.46) / 0.4)
    d.line([(540, 1330 - 120 * k), (540, 1330 + 0)], fill=(255, 255, 255, int(120 * out)), width=3)


def cta(canvas, t):
    if not (77.72 <= t < 81.15): return
    out = 1 - T.ease_io((t - 80.95) / 0.2) if t > 80.95 else 1
    k = T.back_out((t - 77.72) / 0.35)
    b = Image.new("RGBA", (560, 120)); d = ImageDraw.Draw(b)
    d.rounded_rectangle([0, 0, 559, 109], 30, fill=(255, 255, 255, 240))
    d.polygon([(470, 105), (510, 105), (500, 119)], fill=(255, 255, 255, 240))
    tx = T.text_img("اكتب رأيك بالتعليقات 💬".replace("💬", ""), 46, (20, 20, 20), "Black", pad=4)
    b.alpha_composite(tx, ((560 - tx.width) // 2, (110 - tx.height) // 2))
    T.paste_c(canvas, T.scaled(b, 0.5 + 0.5 * k), 540, 1430, alpha=out)
    if t >= 79.22:
        clicked = t >= 79.55
        btn = T.pill("تمّت المتابعة ✓".replace("✓", "") if clicked else "+ تابعني", 54, T.WHITE, (90, 90, 90, 245) if clicked else (235, 30, 45, 250), "Black", 40, 16)
        T.paste_c(canvas, T.scaled(btn, 0.6 + 0.4 * T.back_out((t - 79.22) / 0.3) - (0.06 if 79.48 < t < 79.62 else 0)), 540, 1600, alpha=out)


def intro_kicker(canvas, t):
    if t >= 10.75: return
    k = T.ease_out((t - 0.15) / 0.5)
    a = min(1, max(0, (t - 0.15) / 0.3)) * (1 - T.ease_io((t - 10.45) / 0.3) if t > 10.45 else 1)
    p = T.pill("قصة حقيقية", 40, T.WHITE, (235, 30, 45, 245), "Black")
    T.paste_c(canvas, p, 540, 170 - (1 - k) * 40, alpha=a)
    if t > 0.6:
        n = int(min(1, (t - 0.6) / 1.0) * len("بورسعيد | ١ فبراير ٢٠١٢"))
        tx = T.text_img("بورسعيد | ١ فبراير ٢٠١٢"[:max(1, n)], 52, T.YELLOW, "Black", stroke=5)
        T.paste_c(canvas, tx, 540, 265, alpha=a)


def transition_flash(canvas, t):
    # glitch/flash bridge over the original black gap at 10.70-10.83
    if 10.55 <= t < 11.15:
        k = t - 10.55
        a = max(0, 1 - abs(k - 0.25) / 0.33)
        canvas.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(235 * a))))
        if k < 0.3:
            d = ImageDraw.Draw(canvas)
            rr = np.random.default_rng(int(t * 1000))
            for _ in range(10):
                y = int(rr.integers(0, H)); hh = int(rr.integers(6, 40))
                d.rectangle([0, y, W, y + hh], fill=(235, 30, 45, 140) if rr.random() < 0.5 else (0, 229, 255, 120))
    for ts in (45.40, 61.05):          # subtle light-flash beats
        k = t - ts
        if 0 <= k < 0.3:
            canvas.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(90 * (1 - k / 0.3)))))


def lock_question(canvas, t, t0=19.16, t1=21.30):
    if not (t0 <= t < t1 + 0.25): return
    out = 1 - T.ease_io((t - t1) / 0.25) if t > t1 else 1
    ic = Image.new("RGBA", (260, 260))
    T.lock_icon(ic, (130, 120), 190, (255, 214, 0, 255))
    k = (t - t0)
    shake = math.sin(k * 60) * 10 * max(0, 1 - k / 0.5)
    T.paste_c(canvas, T.scaled(ic, 0.7 + 0.3 * T.back_out(k / 0.3)), 540 + shake, 1440, alpha=min(1, k / 0.1) * out)
    if t > 20.30:
        q = T.text_img("؟", 260, T.RED, "Black", stroke=8)
        T.paste_c(canvas, q, 760, 1400, alpha=min(1, (t - 20.3) / 0.1) * out)
        T.paste_c(canvas, q, 320, 1400, alpha=min(1, (t - 20.3) / 0.1) * out)


def end_card(canvas, t):
    """81.10 → end: plays over the original black tail (music untouched)."""
    if t < 81.10: return
    k = t - 81.10
    # sequence of real photos
    seq = [("portsaid_protest.jpg", 81.10, 84.40, "بورسعيد | ٣ فبراير ٢٠١٢ | «أين حق الشهداء؟»", "Flickr · CC BY-NC-ND"),
           ("martyrs_stencil2.jpg", 84.40, 87.30, "جرافيتي شهداء ألتراس أهلاوي | القاهرة", "Flickr · CC BY")]
    for name, a, b, lab, cr in seq:
        if a <= t < b + 0.4:
            p = (t - a) / (b - a)
            ph = kenburns(name, W, int(W * 0.68), min(1, p), (1.02, 1.15)).convert("RGBA")
            al = min(1, (t - a) / 0.35) * (1 - T.ease_io((t - b) / 0.4) if t > b else 1)
            T.paste_c(canvas, ph, 540, 900, alpha=al)
            if lab:
                T.paste_c(canvas, T.pill(lab, 34, T.WHITE, (0, 0, 0, 200), "ExtraBold"), 540, 900 + ph.height / 2 + 40, alpha=al)
                T.paste_c(canvas, T.text_img(cr, 20, (200, 200, 200), "SemiBold"), 540, 900 + ph.height / 2 + 95, alpha=al)
    # loop line -> leads back into the opening
    if t >= 87.30:
        k2 = t - 87.30
        big = T.glow(T.pad_canvas(T.text_img("٧٢", 300, T.RED, "Black", stroke=10), 40), 30, (255, 0, 20), 1.5)
        T.paste_c(canvas, T.scaled(big, 1 + 0.6 * (1 - T.ease_out(k2 / 0.25))), 540, 820, alpha=min(1, k2 / 0.1))
        if t >= 88.0:
            l2 = T.text_img("شاب طلعوا يحضروا مباراة…", 66, T.WHITE, "Black", stroke=6)
            T.paste_c(canvas, l2, 540, 1040, alpha=min(1, (t - 88.0) / 0.3))
        if t >= 89.0:
            l3 = T.text_img("مين اللي سكّر الباب؟", 88, T.YELLOW, "Black", stroke=7)
            T.paste_c(canvas, T.scaled(l3, 1 + 0.25 * (1 - T.ease_out((t - 89.0) / 0.2))), 540, 1180, alpha=min(1, (t - 89.0) / 0.15))


def frame_overlay(t):
    cv = Image.new("RGBA", (W, H))
    intro_kicker(cv, t)
    for ev in PHOTOS: photo_card(cv, ev, t)
    egypt_map(cv, t); matchup(cv, t); scoreboard(cv, t); recon_panel(cv, t)
    lock_question(cv, t); stamp(cv, t); versus_question(cv, t); cta(cv, t)
    for ev in KINETIC: kinetic(cv, ev, t)
    for ev in COUNTERS: counter(cv, ev, t)
    quote(cv, t)
    captions(cv, t)
    end_card(cv, t)
    transition_flash(cv, t)
    return cv


def main():
    if sys.argv[1] == "still":
        src = os.path.join(ROOT, "src.mov")
        for ts in sys.argv[2:]:
            t = float(ts)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            fr = Image.frombytes("RGB", (W, H), raw).convert("RGBA")
            fr.alpha_composite(frame_overlay(t))
            fr.convert("RGB").save(os.path.join(ROOT, os.environ.get("STILLS", "stills"), f"s_{t:06.2f}.jpg"), quality=88)
        return
    f0, f1, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    src = os.path.join(ROOT, "src.mov")
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"select='between(n\\,{f0}\\,{f1 - 1})'", "-vsync", "0",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30",
                            "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out], stdin=subprocess.PIPE)
    n = f0; fs = W * H * 3
    while n < f1:
        raw = dec.stdout.read(fs)
        if len(raw) < fs: break
        t = n / FPS
        fr = Image.frombytes("RGB", (W, H), raw).convert("RGBA")
        fr.alpha_composite(frame_overlay(t))
        enc.stdin.write(fr.convert("RGB").tobytes()); n += 1
        if n % 150 == 0: print(out, n, flush=True)
    enc.stdin.close(); enc.wait(); dec.wait()
    print("done", out, n - f0, "frames")


if __name__ == "__main__":
    main()
