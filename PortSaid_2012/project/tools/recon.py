"""Illustrative 3D reconstruction of the stadium sequence (clearly labelled as reconstruction).
Simple perspective renderer (numpy projection + PIL polygons, painter's algorithm)."""
import numpy as np, math
from PIL import Image, ImageDraw, ImageFilter
from functools import lru_cache
import textfx as T

PW, PH = 1000, 760
rng = np.random.default_rng(3)

# ---------- geometry (metres) ----------
PX, PY = 52.5, 34.0          # half pitch
TX, TY = 62.0, 44.0          # track outer
def stand_quads():
    """returns list of (name, list of 3D polygons) for 4 stands with 3 tiers each"""
    S = []
    # long sides (y), ends (x)
    for name, axis, sign in [("west", "y", -1), ("east", "y", 1), ("masry_end", "x", -1), ("ahly", "x", 1)]:
        polys = []
        for k in range(3):
            r0, r1 = (TY + 2 + k * 9, TY + 11 + k * 9) if axis == "y" else (TX + 2 + k * 9, TX + 11 + k * 9)
            z0, z1 = 1.5 + k * 6.0, 7.5 + k * 6.0
            L = 58 if axis == "y" else 40
            if axis == "y":
                p = [(-L, sign * r0, z0), (L, sign * r0, z0), (L, sign * r1, z1), (-L, sign * r1, z1)]
            else:
                p = [(sign * r0, -L, z0), (sign * r0, L, z0), (sign * r1, L, z1), (sign * r1, -L, z1)]
            polys.append(p)
        # back wall
        rr = (TY + 29) if axis == "y" else (TX + 29); L = 58 if axis == "y" else 40
        if axis == "y":
            polys.append([(-L, sign * rr, 0), (L, sign * rr, 0), (L, sign * rr, 19.5), (-L, sign * rr, 19.5)])
        else:
            polys.append([(sign * rr, -L, 0), (sign * rr, L, 0), (sign * rr, L, 19.5), (sign * rr, -L, 19.5)])
        S.append((name, polys))
    return S
STANDS = stand_quads()
GATES = [(TX + 29, -14.0, 0.0), (TX + 29, 14.0, 0.0)]       # exits behind the Ahly stand
POLICE = [(TX - 2, -20, 0), (TX - 2, 0, 0), (TX - 2, 20, 0), (TX + 27, -18, 0), (TX + 27, 18, 0)]

def sample_stand(name, n):
    _, polys = next(s for s in STANDS if s[0] == name)
    pts = []
    for i in range(n):
        p = np.array(polys[rng.integers(0, 3)], float)
        u, v = rng.random(), rng.random()
        a = p[0] + (p[1] - p[0]) * u; b = p[3] + (p[2] - p[3]) * u
        pts.append(a + (b - a) * v + np.array([0, 0, 0.6]))
    return np.array(pts)

N_RED = 110                    # ~1,200 fans (1 dot ≈ 11 people)
N_GREEN = 1200                 # ~13,000 fans (1 dot ≈ 11 people)
RED0 = sample_stand("ahly", N_RED)
gs = []
for nm, n in [("west", 420), ("east", 420), ("masry_end", 360)]:
    gs.append(sample_stand(nm, n))
GREEN0 = np.concatenate(gs)
INV = rng.random(N_GREEN) < 0.45            # invaders
PITCH_T = np.c_[rng.uniform(-45, 50, N_GREEN), rng.uniform(-30, 30, N_GREEN), np.zeros(N_GREEN) + 0.4]
AHLY_FRONT = np.c_[rng.uniform(TX - 6, TX + 14, N_GREEN), rng.uniform(-36, 36, N_GREEN), np.zeros(N_GREEN) + 0.5]
AHLY_FRONT[:, 2] = np.clip((AHLY_FRONT[:, 0] - TX - 2) * 0.66, 0.4, 12)
DELAY = rng.random(N_GREEN) * 0.9
RDELAY = rng.random(N_RED) * 0.8
GATE_PICK = rng.integers(0, 2, N_RED)
CRUSH = np.array([GATES[g] for g in GATE_PICK], float) + np.c_[-rng.uniform(1, 9, N_RED), rng.normal(0, 3.2, N_RED), np.zeros(N_RED) + 0.4]

def ease(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

# ---------- camera ----------
def camera(t):
    k = ease((t - 50.2) / 3.0) if t > 50.2 else 0.0
    az = math.radians(198 + 1.1 * (min(t, 50.2) - 29) + (352 - 221.2) * k + 1.0 * max(0, t - 53.2))
    el = math.radians(33 + 22 * k)
    dist = 205 - 70 * k
    tgt = np.array([18.0 + 52 * k, 0, 4 + 2 * k])
    eye = tgt + dist * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    f = tgt - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return eye, f, r, u

def project(P, cam, fov=1.05):
    eye, f, r, u = cam
    d = P - eye
    z = d @ f; x = d @ r; y = d @ u
    s = (PW * 0.5) / math.tan(fov / 2)
    return np.stack([PW / 2 + x / z * s, PH * 0.56 - y / z * s, z], -1)

# ---------- drawing ----------
CY = (0, 229, 255)
def poly(draw, P, cam, fill, outline=None, width=2):
    q = project(np.array(P, float), cam)
    pts = [tuple(p[:2]) for p in q]
    draw.polygon(pts, fill=fill, outline=outline, width=width)

def rrect(cx, cy, hx, hy, n=12, r=8):
    """rounded rectangle polygon in xy plane"""
    pts = []
    for sx, sy, a0 in [(1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)]:
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + sx * (hx - r) + r * math.cos(a), cy + sy * (hy - r) + r * math.sin(a), 0))
    return pts

@lru_cache(None)
def bg():
    im = Image.new("RGBA", (PW, PH))
    a = np.zeros((PH, PW, 4), np.uint8)
    g = np.linspace(0, 1, PH)[:, None]
    a[..., 0] = (8 + 10 * g); a[..., 1] = (12 + 14 * g); a[..., 2] = (22 + 22 * g); a[..., 3] = 236
    return Image.fromarray(a, "RGBA")

def render(t, gate_state=0.0, police_state=0.0, crush=0.0, label=None):
    cam = camera(t)
    im = bg().copy(); d = ImageDraw.Draw(im, "RGBA")
    # floor grid
    for k in range(-140, 141, 20):
        for P in ([(k, -110, 0), (k, 110, 0)], [(-110, k, 0), (130, k, 0)]):
            q = project(np.array(P, float), cam)
            if (q[:, 2] > 5).all():
                d.line([tuple(q[0, :2]), tuple(q[1, :2])], fill=(0, 229, 255, 22), width=1)
    poly(d, rrect(0, 0, TX, TY, r=16), cam, (34, 40, 52, 255), (0, 229, 255, 70))
    poly(d, [(-PX, -PY, 0), (PX, -PY, 0), (PX, PY, 0), (-PX, PY, 0)], cam, (22, 92, 48, 255), (230, 240, 240, 200))
    for P in ([(0, -PY, 0), (0, PY, 0)],):
        q = project(np.array(P, float), cam); d.line([tuple(q[0, :2]), tuple(q[1, :2])], fill=(230, 240, 240, 170), width=2)
    circ = [(9.15 * math.cos(a), 9.15 * math.sin(a), 0) for a in np.linspace(0, 2 * math.pi, 40)]
    q = project(np.array(circ), cam); d.line([tuple(p[:2]) for p in q], fill=(230, 240, 240, 170), width=2)
    for sx in (-1, 1):
        box = [(sx * PX, -20.2, 0), (sx * (PX - 16.5), -20.2, 0), (sx * (PX - 16.5), 20.2, 0), (sx * PX, 20.2, 0)]
        q = project(np.array(box), cam); d.line([tuple(p[:2]) for p in q], fill=(230, 240, 240, 150), width=2)
    # stands sorted far->near
    items = []
    pulse = 0.5 + 0.5 * math.sin(t * 6)
    for name, polys in STANDS:
        for P in polys:
            c = np.array(P).mean(0); z = project(c[None], cam)[0, 2]
            if len(P) == 4 and P[0][2] == 0:   # back wall: translucent
                col = (40, 46, 60, 120) if name != "ahly" else (110, 24, 30, 120); ol = (0, 229, 255, 90) if name != "ahly" else (255, 70, 70, 160)
            elif name == "ahly":
                col = (120 + int(60 * pulse * (t < 32.5)), 28, 34, 245 if t < 50.3 else 150); ol = (255, 70, 70, 230)
            else:
                col = (52, 60, 74, 245); ol = (0, 229, 255, 110)
            items.append((z, "poly", P, col, ol))
    # crowd
    red = RED0.copy()
    if t > 50.3:  # run to exits then pile up at locked gates
        k = ease((t - 50.3 - RDELAY) / 2.0)[:, None]
        red = RED0 + (CRUSH - RED0) * k
        if crush > 0:
            red = red + np.c_[rng.normal(0, 0.5 * crush, N_RED), rng.normal(0, 0.5 * crush, N_RED), np.zeros(N_RED)]
    green = GREEN0.copy()
    gvis = ease((t - 32.2 - DELAY * 1.3) / 0.5)
    if t > 40.0:
        k1 = ease((t - 40.0 - DELAY) / 1.6)[:, None]
        green[INV] = (GREEN0 + (PITCH_T - GREEN0) * k1)[INV]
    if t > 43.9:
        k2 = ease((t - 43.9 - DELAY * 0.8) / 1.3)[:, None]
        green[INV] = (PITCH_T + (AHLY_FRONT - PITCH_T) * k2)[INV]
    xray = t > 50.3
    redq = project(red, cam)
    if not xray:
        for P in redq:
            items.append((P[2], "dot", P, (255, 50, 50, 255), 4.2))
    gp = project(green, cam)
    for i in range(N_GREEN):
        if gvis[i] > 0.02:
            items.append((gp[i, 2], "dot", gp[i], (60, 230, 120, int(255 * gvis[i])), 3.0))
    items.sort(key=lambda x: -x[0])
    for z, kind, P, col, ext in items:
        if kind == "poly":
            poly(d, P, cam, col, ext, 2)
        else:
            x, y = P[0], P[1]; r = ext * 190 / max(z, 30)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    if xray:   # x-ray: show fleeing Ahly fans through the stand structure
        for P in sorted(redq, key=lambda p: -p[2]):
            x, y = P[0], P[1]; r = 4.6 * 190 / max(P[2], 30)
            d.ellipse([x - r - 1.5, y - r - 1.5, x + r + 1.5, y + r + 1.5], fill=(255, 255, 255, 200))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 40, 40, 255))
    # gates
    if gate_state > 0:
        for g in GATES:
            q = project(np.array([g, (g[0], g[1], 6)], float), cam)
            x, y = q[1, :2]; a = int(255 * min(1, gate_state * 2))
            d.rectangle([x - 22, y - 14, x + 22, y + 46], outline=(255, 214, 0, a), width=4)
            if gate_state > 0.5:
                T.lock_icon(im, (int(x), int(y) - 40), 54, (255, 214, 0, a))
    if police_state > 0:
        for p in POLICE:
            q = project(np.array([p, (p[0], p[1], 2)], float), cam)
            x, y = q[1, :2]; a = int(255 * min(1, police_state))
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(60, 140, 255, a), outline=(255, 255, 255, a), width=2)
    if crush > 0:
        for g in GATES:
            q = project(np.array([g], float), cam)[0]
            rr = 40 + 14 * math.sin(t * 9)
            d.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], outline=(255, 40, 40, int(200 * crush)), width=5)
    # frame + header label
    d.rectangle([0, 0, PW - 1, PH - 1], outline=(0, 229, 255, 170), width=3)
    for (cx, cy, sx, sy) in [(0, 0, 1, 1), (PW - 1, 0, -1, 1), (0, PH - 1, 1, -1), (PW - 1, PH - 1, -1, -1)]:
        d.line([(cx, cy), (cx + 46 * sx, cy)], fill=(0, 229, 255, 255), width=8)
        d.line([(cx, cy), (cx, cy + 46 * sy)], fill=(0, 229, 255, 255), width=8)
    if label:
        lb = T.text_img(label, 30, (255, 214, 0), weight="Bold")
        d.rectangle([16, PH - lb.height - 40, 30 + lb.width, PH - 16], fill=(0, 0, 0, 170))
        im.alpha_composite(lb, (24, PH - lb.height - 30))
    return im, cam

def anchor(P, cam):
    q = project(np.array([P], float), cam)[0]; return int(q[0]), int(q[1])
