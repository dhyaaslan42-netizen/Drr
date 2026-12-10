"""Original score + sound design + mix for the Al-Faisaly Ultras reel. Narration stays dominant (ducked bed)."""
import sys, wave, subprocess
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from common import *

SR = 48000
N = int(DUR * SR)
rng = np.random.default_rng(11)


def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
def T(n): return np.arange(n) / SR


def place(buf, sig, t0, gain=1.0, pan=0.0):
    i = int(round(t0 * SR))
    if i >= N: return
    if i < 0: sig = sig[..., -i:]; i = 0
    n = min(sig.shape[-1], N - i)
    if sig.ndim == 2:
        buf[:, i:i + n] += sig[:, :n] * gain; return
    l = np.cos((pan + 1) * np.pi / 4) * 1.414; r = np.sin((pan + 1) * np.pi / 4) * 1.414
    buf[0, i:i + n] += sig[:n] * gain * l
    buf[1, i:i + n] += sig[:n] * gain * r


def make_ir(sec, decay, seed):
    g = np.random.default_rng(seed); n = int(sec * SR); tt = T(n)
    irs = [lp(g.normal(0, 1, n) * np.exp(-tt * decay), 7000) for _ in range(2)]
    return [ir / np.abs(ir).sum() * 30 for ir in irs]


IR_BIG = make_ir(3.2, 2.4, 1)
IR_ROOM = make_ir(1.2, 5.0, 2)


def reverb(x, ir, wet):
    out = x.copy()
    for c in range(2):
        out[c] += fftconvolve(x[c], ir[c])[:x.shape[1]] * wet
    return out


# ---------------------------------------------------------------- SFX
def impact(big=1.0, dur=3.2):
    n = int(dur * SR); tt = T(n)
    f = 30 + 55 * np.exp(-tt * 10)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.4)
    sub = np.sin(2 * np.pi * 36 * tt) * np.exp(-tt * 1.9) * 0.7
    thump = lp(rng.normal(0, 1, n), 700) * np.exp(-tt * 20) * 1.1
    crack = hp(rng.normal(0, 1, n), 2200) * np.exp(-tt * 35) * 0.35
    metal = sum(np.sin(2 * np.pi * fr * tt) for fr in (311, 467, 733)) * np.exp(-tt * 3.5) * 0.05
    return np.tanh((boom + sub + thump + crack + metal) * 1.5 * big) * 0.85


def taiko(pitch=70, dur=1.2):
    n = int(dur * SR); tt = T(n)
    f = pitch * (1 + 0.6 * np.exp(-tt * 30))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 5)
    s += lp(rng.normal(0, 1, n), 1200) * np.exp(-tt * 40) * 0.6
    return np.tanh(s * 1.6) * 0.8


def kick(dur=0.5):
    n = int(dur * SR); tt = T(n)
    f = 48 + 110 * np.exp(-tt * 35)
    return np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9) * 2) * 0.8


def snare(dur=0.3):
    n = int(dur * SR); tt = T(n)
    return (bp(rng.normal(0, 1, n), 1500, 7000) * np.exp(-tt * 22) * 0.6 + np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 30) * 0.4)


def whoosh(dur=0.6):
    n = int(dur * SR); tt = T(n); x = rng.normal(0, 1, n); out = np.zeros(n); blk = 1024
    for i in range(0, n, blk):
        k = i / n; fc = 250 + 5000 * (np.sin(np.pi * k) ** 2)
        seg = x[max(0, i - 2048):i + blk]
        y = bp(seg, fc * 0.6, min(fc * 1.7, 20000))[-min(blk, n - i):]
        out[i:i + len(y)] = y
    return out * np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 2 * 1.4


def heartbeat():
    n = int(0.6 * SR); tt = T(n)
    def thud(d): return np.sin(2 * np.pi * (52 + 30 * np.exp(-(tt - d).clip(0) * 40)) * (tt - d).clip(0)) * np.exp(-(tt - d).clip(0) * 14) * (tt >= d)
    return lp(thud(0) + 0.7 * thud(0.17), 180) * 1.3


def tick(f=1800):
    n = int(0.08 * SR); tt = T(n)
    return hp(rng.normal(0, 1, n), 3500) * np.exp(-tt * 140) * 0.5 + np.sin(2 * np.pi * f * tt) * np.exp(-tt * 90) * 0.35


def key_click():
    n = int(0.06 * SR); tt = T(n)
    return (bp(rng.normal(0, 1, n), 1800, 6000) * np.exp(-tt * 160) * 0.7 + np.sin(2 * np.pi * rng.uniform(380, 520) * tt) * np.exp(-tt * 120) * 0.3)


def shutter():
    n = int(0.35 * SR); tt = T(n)
    c1 = hp(rng.normal(0, 1, n), 2000) * np.exp(-tt * 120)
    d = int(0.085 * SR); c2 = np.zeros(n); c2[d:] = hp(rng.normal(0, 1, n - d), 1500) * np.exp(-T(n - d) * 90)
    mech = bp(rng.normal(0, 1, n), 300, 1800) * np.exp(-tt * 30) * 0.3
    return (c1 + 0.8 * c2 + mech) * 0.7


def riser(dur):
    n = int(dur * SR); tt = T(n); k = tt / dur
    f = 90 * 2 ** (k * 3.5)
    tone = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)) * 0.3
    nz = hp(rng.normal(0, 1, n), 1200) * 0.45
    return (tone + nz) * k ** 2.4


def blip(f=1200, dur=0.09):
    n = int(dur * SR); tt = T(n)
    return np.sin(2 * np.pi * f * tt) * np.minimum(1, tt / 0.003) * np.exp(-tt * 30) * 0.5


def crackle(dur):
    n = int(dur * SR); out = hp(rng.normal(0, 1, n), 3000) * 0.05
    for _ in range(int(dur * 90)):
        i = rng.integers(0, n - 400); out[i:i + 400] += hp(rng.normal(0, 1, 400), 1500) * np.exp(-T(400) * 300) * rng.uniform(0.2, 0.8)
    return out * np.sin(np.pi * np.linspace(0, 1, n))


def shimmer(dur):
    n = int(dur * SR); tt = T(n); s = np.zeros(n)
    for f in (1174.7, 1396.9, 1760, 2349.3):
        s += np.sin(2 * np.pi * f * tt + rng.random() * 6) * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(3, 7) * tt))
    return s * np.sin(np.pi * np.clip(tt / dur, 0, 1)) * 0.08


# ---------------------------------------------------------------- music
def nf(name):
    names = {'C': 0, 'C#': 1, 'D': 2, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'Ab': 8, 'A': 9, 'Bb': 10, 'B': 11}
    return 440 * 2 ** ((names[name[:-1]] + 12 * (int(name[-1]) + 1) - 69) / 12)


def strings(notes, dur, att=0.8, rel=0.8, bright=1400):
    n = int(dur * SR); tt = T(n); s = np.zeros(n)
    for no in notes:
        f = nf(no)
        for det in (-0.09, 0.0, 0.08):
            ff = f * 2 ** (det / 12) * (1 + 0.003 * np.sin(2 * np.pi * 5.2 * tt + rng.random() * 6))
            s += 2 * ((np.cumsum(ff) / SR + rng.random()) % 1) - 1
    s = lp(s, bright, 2) / (len(notes) * 3)
    e = np.minimum(1, tt / att) * np.clip((dur - tt) / rel, 0, 1)
    return s * e


def ostinato(notes, dur, step, bright=1600, decay=16):
    n = int(dur * SR); tt = T(n); out = np.zeros(n)
    k = 0; t = 0.0
    while t < dur:
        f = nf(notes[k % len(notes)]); m = int(step * SR); i = int(t * SR)
        seg_t = T(min(m, n - i))
        saw = 2 * ((f * seg_t) % 1) - 1
        out[i:i + len(seg_t)] += saw * np.exp(-seg_t * decay)
        t += step; k += 1
    return lp(out, bright, 2)


def sub(f, dur):
    n = int(dur * SR); tt = T(n)
    return np.sin(2 * np.pi * f * tt) * np.minimum(1, tt / 0.5) * np.clip((dur - tt) / 0.5, 0, 1)


BEAT = 0.6  # 100 bpm


def build_music():
    m = np.zeros((2, N))
    def st(notes, t0, t1, g, br=1400, att=0.6):
        s = strings(notes, t1 - t0 + 0.8, att, 0.9, br)
        place(m, s, t0, g, -0.35); place(m, np.roll(s, 700), t0, g, 0.35)
    # HOOK: driving minor chord + taiko
    st(['D2', 'A2', 'D3', 'F3', 'A3'], 0.0, 4.2, 0.55, 1600, 0.05)
    place(m, ostinato(['D3', 'D3', 'A3', 'D3', 'F3', 'D3', 'A3', 'C4'], 4.1, BEAT / 4, 2000), 0.21, 0.22)
    for tb in np.arange(0.21, 4.1, BEAT):
        place(m, taiko(68), tb, 0.55); place(m, taiko(110, 0.5), tb + BEAT / 2, 0.25, 0.3)
    # SUPERHOOK: dark drone
    st(['D2', 'A2', 'Eb3'], 4.14, 11.6, 0.35, 700, 1.0)
    place(m, np.stack([sub(36.7, 7.4)] * 2), 4.14, 0.35)
    st(['A4', 'Bb4'], 6.0, 11.5, 0.05, 3000, 2.0)
    # 2006 BODY: investigative pulse
    prog = [(['D2', 'A2', 'F3', 'A3'], 11.88), (['Bb1', 'F2', 'D3', 'F3'], 14.28), (['G1', 'D2', 'Bb2', 'D3'], 16.68)]
    for notes, t0 in prog:
        st(notes, t0, t0 + 2.4, 0.42, 1100, 0.15)
    place(m, ostinato(['D3', 'A3', 'F3', 'A3'], 6.8, BEAT / 4, 1300, 20), 11.88, 0.20, -0.2)
    for tb in np.arange(11.88, 18.6, BEAT):
        place(m, kick(), tb, 0.35)
    # the idea fades -> logo hope
    st(['A1', 'E2', 'C#3', 'E3'], 18.64, 20.88, 0.30, 800, 0.3)
    st(['F2', 'C3', 'A3', 'C4', 'F4'], 20.88, 22.7, 0.40, 1800, 0.4)
    # REHOOK build
    st(['D2', 'A2', 'D3', 'F3'], 22.62, 27.0, 0.40, 1200, 0.3)
    st(['Bb1', 'F2', 'D3', 'F3', 'Bb3'], 27.0, 30.0, 0.45, 1500, 0.3)
    st(['C2', 'G2', 'E3', 'G3', 'C4'], 30.0, 33.4, 0.48, 1900, 0.3)
    place(m, ostinato(['D3', 'F3', 'A3', 'D4'], 10.8, BEAT / 4, 1500, 14), 22.62, 0.22, 0.2)
    for tb in np.arange(24.64, 33.3, BEAT):
        place(m, kick(), tb, 0.45)
    for tb in np.arange(31.6, 33.35, BEAT / 4 * (1 if True else 1)):
        place(m, snare(), tb, 0.10 + 0.25 * (tb - 31.6) / 1.75, rng.uniform(-0.3, 0.3))
    # PEAK: 22 Oct 2013
    pk = [(['D2', 'A2', 'D3', 'F3', 'A3', 'D4'], 33.40, 35.80), (['Bb1', 'F2', 'D3', 'F3', 'Bb3', 'D4'], 35.80, 38.20),
          (['F2', 'C3', 'F3', 'A3', 'C4', 'F4'], 38.20, 40.66), (['C2', 'G2', 'E3', 'G3', 'C4', 'E4'], 40.66, 43.62)]
    for notes, t0, t1 in pk:
        st(notes, t0, t1, 0.55, 2400, 0.08)
    place(m, ostinato(['D4', 'A3', 'F4', 'A3', 'D4', 'A3', 'E4', 'C4'], 10.2, BEAT / 4, 2600, 12), 33.40, 0.20)
    for tb in np.arange(33.40, 43.55, BEAT):
        place(m, taiko(64), tb, 0.6); place(m, kick(), tb, 0.35)
        place(m, taiko(120, 0.4), tb + BEAT * 0.5, 0.25, -0.4); place(m, taiko(140, 0.4), tb + BEAT * 0.75, 0.18, 0.4)
    for tb in np.arange(33.40 + BEAT, 43.55, BEAT * 2):
        place(m, snare(), tb, 0.30)
    # DROP: "only dozens"
    place(m, np.stack([sub(36.7, 2.5)] * 2), 43.62, 0.3)
    st(['D3', 'F3'], 43.62, 46.0, 0.12, 600, 0.5)
    # REBUILD + CTA
    st(['Bb1', 'F2', 'D3', 'F3'], 46.08, 47.9, 0.35, 1200, 0.2)
    place(m, ostinato(['D3', 'D3', 'F3', 'A3'], 1.8, BEAT / 4, 1800, 14), 46.08, 0.22)
    st(['D2', 'A2', 'D3', 'F3', 'A3', 'D4'], 47.90, 51.1, 0.55, 2200, 0.05)
    place(m, ostinato(['D4', 'A3', 'F4', 'A3'], 2.6, BEAT / 4, 2400, 12), 48.35, 0.20)
    for tb in np.arange(47.90, 50.9, BEAT):
        place(m, taiko(64), tb, 0.5); place(m, kick(), tb, 0.3)
    m = reverb(m, IR_BIG, 0.55)
    # hard silence right before big reveals (cinematic gaps)
    g = np.ones(N)
    for a, b in ((11.70, 11.88), (33.25, 33.40), (47.80, 47.90)):
        i0, i1 = int(a * SR), int(b * SR); g[i0:i1] = np.linspace(1, 0.1, i1 - i0)
    # fade-out tail for loop
    i = int(50.94 * SR); g[i:] *= np.linspace(1, 0.35, N - i)
    return m * g


def build_music_track(path, start):
    """Licensed track placed so its build/climax follow the story; synthesized drums carry only the 4 s hook."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '2', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
    tr = np.frombuffer(raw, np.int16).astype(np.float32).reshape(-1, 2).T / 32768
    m = np.zeros((2, N)); place(m, tr, start, 1.0)
    i0 = int(start * SR); xf = int(0.5 * SR)
    m[:, i0:i0 + xf] *= np.linspace(0, 1, xf)
    ref = np.sqrt(np.mean(m[:, int(36 * SR):int(43 * SR)] ** 2))      # climax level of the track
    # hook: synthesized taiko/strings, then hand over to the track
    hook = build_music()
    hook[:, int(4.6 * SR):] = 0
    a, b = int(3.9 * SR), int(4.6 * SR); hook[:, a:b] *= np.linspace(1, 0, b - a)
    hook *= ref / (np.sqrt(np.mean(hook[:, :int(3.9 * SR)] ** 2)) + 1e-9) * 0.9
    m = m + hook
    g = np.ones(N)
    for a, b in ((11.70, 11.88), (33.25, 33.40), (47.80, 47.90)):    # breath before reveals
        i0, i1 = int(a * SR), int(b * SR); g[i0:i1] = np.linspace(1, 0.15, i1 - i0)
    a, b = int(43.62 * SR), int(46.08 * SR)                            # "only dozens": pull the music back
    g[a:b] = 0.3; g[a - int(0.08 * SR):a] = np.linspace(1, 0.3, int(0.08 * SR)); g[b:b + int(0.4 * SR)] = np.linspace(0.3, 1, int(0.4 * SR))
    i = int(50.94 * SR); g[i:] *= np.linspace(1, 0.0, N - i)
    return m * g


def build_sfx():
    s = np.zeros((2, N))
    for tm, big, gn in [(0.21, 1.2, 0.9), (1.26, 0.6, 0.4), (5.21, 1.1, 0.8), (11.88, 1.2, 0.85), (24.64, 0.8, 0.55),
                        (33.40, 1.1, 0.8), (34.48, 1.4, 0.95), (35.33, 0.8, 0.5), (40.66, 1.2, 0.85), (41.16, 0.7, 0.45),
                        (47.90, 1.3, 0.9), (50.94, 1.3, 0.9)]:
        place(s, impact(big), tm - 0.01, gn)
    for c in WHIP_CUTS:
        w = whoosh(0.5); place(s, w, c - 0.32, 0.45, -0.4); place(s, w[::-1] * 0.5, c - 0.05, 0.25, 0.4)
    for c in (2.62, 18.64, 20.88, 32.46, 46.08):
        place(s, whoosh(0.7), c - 0.45, 0.35)
    for tb in np.arange(4.30, 8.1, 0.83):
        place(s, heartbeat(), tb, 0.9)
    for tb in np.arange(43.70, 46.0, 0.78):
        place(s, heartbeat(), tb, 0.9)
    for tb in np.arange(8.2, 10.0, 0.5):  # clock ticking into the reveal
        place(s, tick(1500), tb, 0.35, 0.3)
    for tb in np.arange(10.0, 11.7, 0.25):
        place(s, tick(1700), tb, 0.35, 0.3)
    place(s, riser(1.75), 10.0, 0.55)
    for k in range(7):  # rolling years
        place(s, tick(2000), 22.62 + k * 0.26, 0.45, -0.2); place(s, blip(880, 0.08), 22.62 + k * 0.26, 0.10)
    for k in range(10):  # ten figures light up
        place(s, blip(660 * 2 ** (k / 12), 0.12), 24.64 + k * 0.075, 0.22, -0.6 + k * 0.13)
    for k in range(12):  # typing on the case file
        place(s, key_click(), 12.18 + k * 0.055 + rng.uniform(0, 0.02), 0.35, rng.uniform(-0.3, 0.3))
    for li in range(9):  # redaction lines being typed
        for k in range(4):
            place(s, key_click(), 28.34 + 0.15 + li * 0.13 + k * 0.03, 0.30, rng.uniform(-0.4, 0.4))
    place(s, impact(0.5, 1.0), 29.56, 0.45)  # stamp
    place(s, key_click() * 2, 29.56, 0.6)
    for tb in np.arange(32.46, 33.35, 1 / 18):  # flicking calendar pages
        place(s, tick(2600), tb, 0.18, rng.uniform(-0.5, 0.5))
    place(s, riser(2.2), 31.2, 0.55)
    place(s, riser(1.2), 39.46, 0.45)
    place(s, riser(1.1), 46.80, 0.5)
    place(s, riser(1.3), 49.64, 0.35)
    for tb in np.arange(47.67, 47.9, 0.03):
        place(s, tick(2200), tb, 0.2)
    place(s, shutter(), 18.64, 0.8)
    place(s, shutter(), 42.44, 0.8)
    place(s, crackle(1.3), 19.62, 0.9)
    place(s, shimmer(1.8), 20.88, 0.9)
    place(s, impact(0.6), 21.98, 0.35)
    for k in range(6):  # tag + CTA box typing
        place(s, key_click(), 40.70 + k * 0.05, 0.25)
        place(s, key_click(), 48.50 + k * 0.05, 0.25)
    return reverb(s, IR_ROOM, 0.35)


def crowd_bed():
    """Real stadium sound from the supporters' clips (b1 night, b3 day)."""
    def load(name, ss, dur):
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(ss), '-t', str(dur), '-i', SOURCES[name], '-ac', '2', '-ar', str(SR),
                              '-f', 's16le', '-'], capture_output=True).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32).reshape(-1, 2).T / 32768
        return x
    c = np.zeros((2, N))
    def put(name, ss, t0, t1, g, fi=0.3, fo=0.4):
        x = load(name, ss, t1 - t0)
        n = x.shape[1]; e = np.ones(n)
        a, b = int(fi * SR), int(fo * SR)
        e[:a] = np.linspace(0, 1, a); e[-b:] = np.linspace(1, 0, b)
        place(c, x * e, t0, g)
    put('b1', 5.4, 0.0, 4.5, 0.55, 0.02, 0.8)
    put('b3', 0.0, 33.4, 40.8, 0.22, 0.8, 0.5)
    put('b1', 0.3, 40.55, 43.8, 0.60, 0.05, 0.4)
    put('b3', 9.0, 46.0, 48.6, 0.35, 0.4, 0.3)
    put('b3', 11.4, 47.85, 51.1, 0.55, 0.02, 1.4)
    return c


def load_voice(path):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    v = np.zeros(N); v[:min(N, len(x))] = x[:N]
    return v


def envelope(v, att=0.01, rel=0.30):
    r = np.sqrt(np.convolve(v ** 2, np.ones(480) / 480, 'same'))
    out = np.zeros_like(r); a = np.exp(-1 / (att * SR)); b = np.exp(-1 / (rel * SR)); y = 0.0
    # vectorised-ish one-pole follower on a decimated grid
    dec = 48; rd = r[::dec]; o = np.zeros_like(rd); a = np.exp(-dec / (att * SR)); b = np.exp(-dec / (rel * SR))
    for i, xv in enumerate(rd):
        y = a * y + (1 - a) * xv if xv > y else b * y + (1 - b) * xv
        o[i] = y
    return np.interp(np.arange(len(v)), np.arange(len(o)) * dec, o)


def echo_words(v):
    """Echo/reverb tail on selected shocking words (sits under the dry voice)."""
    out = np.zeros((2, N))
    for a, b in ((5.21, 6.38), (34.48, 35.28), (47.90, 48.40)):
        i0, i1 = int(a * SR), int(b * SR)
        seg = v[i0:i1] * np.hanning(i1 - i0) ** 0.3
        for k, (dl, g, pan) in enumerate(((0.22, 0.35, -0.5), (0.44, 0.22, 0.5), (0.66, 0.13, -0.3))):
            place(out, lp(seg, 3500), b + dl - (b - a) * 0.6, g, pan)
    return reverb(out, IR_BIG, 0.8)


def wr(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x.T * 32767).astype(np.int16).tobytes())


def db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


if __name__ == '__main__':
    voice_path, out_dir = sys.argv[1], sys.argv[2]
    v = load_voice(voice_path)
    import os
    track = os.environ.get('MUSIC_TRACK')
    mus = build_music_track(track, float(os.environ.get('MUSIC_START', '3.9'))) if track else build_music()
    sfx = build_sfx(); crowd = crowd_bed(); ech = echo_words(v)
    # normalise stems, then set static levels relative to the voice
    if track:
        # slow leveler: bring the track to a story-shaped target level (dBFS, before ducking)
        tgt_pts = [(0, -17), (4.0, -17), (4.6, -23), (11.6, -23), (11.9, -22), (22.4, -22), (22.8, -20), (33.2, -19),
                   (33.5, -16), (43.5, -15), (43.7, -27), (46.0, -27), (46.4, -17), (51.1, -17)]
        tgt = np.interp(np.arange(N) / SR, [a for a, _ in tgt_pts], [b for _, b in tgt_pts])
        k = int(0.8 * SR)
        env = np.sqrt(np.convolve(mus.mean(axis=0) ** 2, np.ones(k) / k, 'same')) + 1e-6
        gl = np.clip(10 ** (tgt / 20) / env, 0, 10 ** (24 / 20))
        gl = np.convolve(gl, np.ones(k) / k, 'same')
        mus = mus * gl
        # keep the scripted dips (breaths, drop, final fade) that the leveler would otherwise undo
        mus *= np.interp(np.arange(N) / SR, [0, 11.70, 11.80, 11.88, 33.25, 33.33, 33.40, 47.80, 47.86, 47.90, 50.94, 51.1],
                         [1, 1, 0.2, 1, 1, 0.2, 1, 1, 0.2, 1, 1, 0])
        MUS_GAIN = 1.0
    else:
        mus /= np.abs(mus).max(); MUS_GAIN = 0.30
    sfx /= np.abs(sfx).max(); crowd /= np.abs(crowd).max() + 1e-9
    env = envelope(v)
    thr = np.percentile(env[env > 1e-4], 40)
    speech = np.clip(env / thr, 0, 1)                     # 1 while talking
    duck_m = 1 - 0.68 * speech                            # ~ -10 dB under narration
    duck_s = 1 - 0.45 * speech                            # ~ -5 dB
    mus_l = mus * MUS_GAIN * duck_m
    sfx_l = sfx * 0.42 * duck_s
    crowd_l = crowd * 0.32 * (1 - 0.55 * speech)
    vox = np.stack([v, v]) * 1.0
    bed = mus_l + sfx_l + crowd_l + ech * 0.5
    # voice-keyed bed limiter: while the narrator speaks, the bed is held >= MARGIN dB under the voice
    MARGIN = 10.0
    def env_fast(x, w=0.05):
        k = int(w * SR); return np.sqrt(np.convolve(x ** 2, np.ones(k) / k, 'same')) + 1e-7
    ve = env_fast(v); be = env_fast(bed.mean(axis=0) * 1.0 + 0.5 * (bed[0] - bed[1]) * 0)
    be = np.maximum(env_fast(bed[0]), env_fast(bed[1]))
    target = ve * 10 ** (-MARGIN / 20)
    g = np.where(speech > 0.15, np.minimum(1.0, target / be), 1.0)
    # smooth: fast attack (gain drops quickly), 120 ms release, look-ahead 20 ms
    dec = 48; gd = g[::dec].copy()
    la = int(0.02 * SR / dec)
    gd = np.minimum(gd, np.concatenate([gd[la:], np.ones(la)]))
    rel = np.exp(-dec / (0.12 * SR)); y = 1.0
    for i in range(len(gd)):
        y = gd[i] if gd[i] < y else rel * y + (1 - rel) * gd[i]
        gd[i] = y
    g = np.interp(np.arange(N), np.arange(len(gd)) * dec, gd)
    bed = bed * g
    mus_l, sfx_l, crowd_l = mus_l * g, sfx_l * g, crowd_l * g
    mix = vox + bed
    for name, x in (('music', mus_l), ('sfx', sfx_l), ('crowd', crowd_l), ('voice', vox), ('mix', mix)):
        wr(f'{out_dir}/{name}.wav', x / max(1.0, np.abs(mix).max()))
    # voice-vs-bed check in 400 ms windows where the narrator is talking
    win = int(0.4 * SR); worst = 99
    for i in range(0, N - win, win // 2):
        if speech[i:i + win].mean() > 0.8:
            d = db(vox[0, i:i + win]) - db(bed[:, i:i + win])
            worst = min(worst, d)
    print(f'worst voice-over-bed margin while speaking: {worst:.1f} dB')
