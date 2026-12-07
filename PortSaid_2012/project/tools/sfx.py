"""Procedurally synthesised sound effects (no music). 48 kHz stereo float32 .wav files."""
import numpy as np, os
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

SR = 48000
rng = np.random.default_rng(7)
OUT = os.path.join(os.path.dirname(__file__), "..", "sfx")
os.makedirs(OUT, exist_ok=True)


def bp(x, lo, hi, order=2):
    sos = butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return sosfilt(sos, x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, btype="low", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, btype="high", fs=SR, output="sos"), x)


def env(n, a, r, curve=2.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / r)
    return e ** (curve / 2)


def sweep_filter(x, f0, f1, q=3.0, blocks=200):
    """time-varying band-pass by block processing (cheap)."""
    n = len(x); out = np.zeros(n); bl = n // blocks + 1
    for i in range(blocks):
        s, e = i * bl, min(n, (i + 1) * bl + 256)
        if s >= n: break
        f = f0 * (f1 / f0) ** (i / blocks)
        lo, hi = max(40, f / (1 + 1 / q)), min(SR / 2 - 100, f * (1 + 1 / q))
        y = bp(x[max(0, s - 2048):e], lo, hi)
        y = y[(s - max(0, s - 2048)):]
        w = np.ones(len(y))
        out[s:s + len(y)] += y[: n - s] * w[: n - s] if s + len(y) <= n else y[: n - s]
    return out


def stereo(x, width=0.0, pan=0.0):
    l = x * (1 - max(0, pan)); r = x * (1 + min(0, pan))
    if width:
        d = int(SR * 0.012 * width)
        r = np.concatenate([np.zeros(d), r[:-d]]) if d else r
    return np.stack([l, r], 1)


def norm(x, peak=0.9):
    m = np.abs(x).max()
    return x / m * peak if m else x


def save(name, x):
    if x.ndim == 1: x = stereo(x)
    wavfile.write(os.path.join(OUT, name + ".wav"), SR, norm(x).astype(np.float32))


def whoosh(dur=0.55, f0=300, f1=3500, name="whoosh"):
    n = int(SR * dur); t = np.arange(n) / SR
    x = rng.standard_normal(n)
    y = sweep_filter(x, f0, f1, q=2.2)
    shape = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
    # asymmetric: quick build, slower tail
    shape *= np.clip(t / (dur * 0.55), 0, 1) ** 0.5
    y = y * shape
    L = y; R = np.concatenate([np.zeros(240), y[:-240]])
    pan = np.linspace(-0.6, 0.6, n)
    save(name, np.stack([L * (1 - pan) , R * (1 + pan)], 1))


def shutter():
    n = int(SR * 0.32); x = np.zeros(n)
    for t0, g, f in [(0.0, 1.0, 4200), (0.012, 0.6, 2500), (0.085, 0.8, 3600), (0.1, 0.4, 1800)]:
        s = int(t0 * SR); m = int(0.03 * SR)
        c = rng.standard_normal(m) * env(m, 0.0005, 0.006)
        c = bp(c, f * 0.5, min(f * 2, 20000))
        x[s:s + m] += c * g
    # mechanical body
    m = int(0.2 * SR); t = np.arange(m) / SR
    x[:m] += 0.25 * np.sin(2 * np.pi * 180 * t) * env(m, 0.001, 0.02)
    save("shutter", x)


def impact(name="impact", f=48, dur=2.2, noise=0.5, sub=1.0):
    n = int(SR * dur); t = np.arange(n) / SR
    pitch = f * (1 + 2.5 * np.exp(-t / 0.03))
    ph = 2 * np.pi * np.cumsum(pitch) / SR
    body = np.sin(ph) * env(n, 0.002, 0.55) * sub
    crack = lp(rng.standard_normal(n), 2500) * env(n, 0.001, 0.07) * noise
    tail = lp(rng.standard_normal(n), 400) * env(n, 0.02, 0.9) * 0.25
    x = np.tanh(1.6 * (body + crack + tail))
    save(name, stereo(x, width=0.6))


def deep_hit():
    impact("deephit", f=36, dur=3.2, noise=0.25, sub=1.2)


def riser(dur=2.0, name="riser"):
    n = int(SR * dur); t = np.arange(n) / SR
    x = sweep_filter(rng.standard_normal(n), 200, 6000, q=4)
    tone = sum(np.sin(2 * np.pi * np.cumsum(110 * k * (1 + 1.5 * (t / dur) ** 2)) / SR) / k for k in (1, 2, 3))
    y = (x * 0.8 + tone * 0.25) * (t / dur) ** 2.2
    y[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    save(name, stereo(y, width=0.8))


def glitch():
    n = int(SR * 0.42); x = np.zeros(n); pos = 0
    while pos < n - 800:
        m = int(rng.integers(600, 4000))
        kind = rng.integers(0, 3)
        tt = np.arange(m) / SR
        if kind == 0: seg = np.sign(np.sin(2 * np.pi * rng.integers(200, 1800) * tt))
        elif kind == 1: seg = rng.standard_normal(m)
        else: seg = np.round(np.sin(2 * np.pi * rng.integers(60, 400) * tt) * 4) / 4
        seg *= rng.uniform(0.3, 1.0)
        e = min(n, pos + m); x[pos:e] = seg[: e - pos]
        pos += m + int(rng.integers(0, 1500))
    x = hp(x, 120)
    save("glitch", stereo(x * 0.7, width=0.3))


def click(name="click", f=2800):
    n = int(SR * 0.08); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * env(n, 0.0003, 0.008) + bp(rng.standard_normal(n), 2000, 9000) * env(n, 0.0002, 0.003) * 0.6
    save(name, x)


def ui_blip():
    n = int(SR * 0.18); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * np.where(t < 0.06, 1320, 1760) * t) * env(n, 0.002, 0.05)
    save("ui", x * 0.7)


def typewriter():
    n = int(SR * 0.06)
    x = bp(rng.standard_normal(n), 1500, 7000) * env(n, 0.0003, 0.006)
    x[:int(0.004*SR)] += 0.3 * np.sin(2*np.pi*900*np.arange(int(0.004*SR))/SR)
    save("type", x)


def heartbeat():
    n = int(SR * 1.0); x = np.zeros(n)
    for t0, g in [(0.0, 1.0), (0.22, 0.7)]:
        s = int(t0 * SR); m = int(0.25 * SR); t = np.arange(m) / SR
        x[s:s + m] += g * np.sin(2 * np.pi * (55 + 25 * np.exp(-t / 0.02)) * t) * env(m, 0.004, 0.06)
    save("heartbeat", np.tanh(2 * x))


def whistle():
    """referee whistle (pea whistle: tone + fast AM trill)"""
    n = int(SR * 1.1); t = np.arange(n) / SR
    f = 2900 + 60 * np.sin(2 * np.pi * 5 * t)
    am = 0.65 + 0.35 * np.sin(2 * np.pi * 38 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * am + 0.15 * bp(rng.standard_normal(n), 2500, 4000)
    e = np.clip(t / 0.03, 0, 1) * np.clip((1.1 - t) / 0.12, 0, 1)
    save("whistle", x * e * 0.5)


def stamp():
    n = int(SR * 0.9); t = np.arange(n) / SR
    thud = np.sin(2 * np.pi * (90 + 200 * np.exp(-t / 0.01)) * t) * env(n, 0.001, 0.08)
    slap = bp(rng.standard_normal(n), 300, 5000) * env(n, 0.0005, 0.025)
    save("stamp", np.tanh(2 * (thud + slap)))


def lock():
    n = int(SR * 0.5); x = np.zeros(n)
    for t0, f, g in [(0, 1800, 1), (0.09, 1200, 0.8), (0.11, 2600, 0.6)]:
        s = int(t0 * SR); m = int(0.06 * SR); tt = np.arange(m) / SR
        x[s:s + m] += g * (np.sin(2 * np.pi * f * tt) + 0.6 * bp(rng.standard_normal(m), 1500, 8000)) * env(m, 0.0003, 0.012)
    m = int(0.3 * SR); tt = np.arange(m) / SR
    x[int(0.1*SR):int(0.1*SR)+m] += 0.4*np.sin(2*np.pi*140*tt)*env(m,0.001,0.05)
    save("lock", x)


def flash():
    n = int(SR * 0.9); t = np.arange(n) / SR
    x = sweep_filter(rng.standard_normal(n), 9000, 600, q=1.5) * env(n, 0.003, 0.25)
    save("flash", stereo(x, width=1))


def drone_swell(dur=4.0):
    """atmospheric low swell (non-musical noise bed)"""
    n = int(SR * dur); t = np.arange(n) / SR
    x = lp(rng.standard_normal(n), 220, 4) * 3
    e = np.sin(np.pi * t / dur) ** 2
    save("atmos", stereo(x * e, width=1))


if __name__ == "__main__":
    whoosh(); whoosh(0.35, 600, 6000, "whoosh_short"); whoosh(0.9, 150, 2000, "whoosh_long")
    shutter(); impact(); deep_hit(); riser(); riser(1.2, "riser_short"); glitch(); click(); click("click_low", 1400)
    ui_blip(); typewriter(); heartbeat(); whistle(); stamp(); lock(); flash(); drone_swell()
    print(sorted(os.listdir(OUT)))
