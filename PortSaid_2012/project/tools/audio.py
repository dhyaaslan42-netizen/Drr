"""Audio post: gentle voice processing on the speech section only (10.75-81.10 s), cinematic echoes,
synchronised SFX, final level. The user's music (chant intro / outro and the bed under the voice) is
never replaced and no music is added."""
import os, sys, subprocess, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from timeline import SFX, ECHO
ROOT = os.path.join(HERE, ".."); SR = 48000

def run(*a): subprocess.run(a, check=True)

# 1) voice chain on the whole file (rendered once), then used only inside the speech window
chain = ("highpass=f=70:poles=2,"
         "afftdn=nr=6:nf=-42:tn=1,"
         "equalizer=f=220:t=q:w=1.0:g=-1.5,"
         "equalizer=f=3200:t=q:w=1.2:g=2.0,"
         "equalizer=f=7500:t=q:w=1.5:g=-1.0,"
         "deesser=i=0.35:m=0.5:f=0.5,"
         "acompressor=threshold=-21dB:ratio=2.2:attack=8:release=140:makeup=1.6")
run("ffmpeg", "-v", "error", "-y", "-i", os.path.join(ROOT, "orig.wav"), "-af", chain, "-c:a", "pcm_f32le", os.path.join(ROOT, "voice_proc.wav"))

def rd(p):
    sr, a = wavfile.read(p); assert sr == SR
    a = a.astype(np.float64)
    if a.dtype != np.float64 or np.abs(a).max() > 2: pass
    if np.abs(a).max() > 4: a /= 2 ** 31
    return a if a.ndim == 2 else np.stack([a, a], 1)

orig = rd(os.path.join(ROOT, "orig.wav")); proc = rd(os.path.join(ROOT, "voice_proc.wav"))
n = min(len(orig), len(proc)); orig, proc = orig[:n], proc[:n]
# loudness-match processed section to original so the music/voice balance doesn't jump
a0, a1 = int(10.75 * SR), int(81.10 * SR)
g = np.sqrt((orig[a0:a1] ** 2).mean() / (proc[a0:a1] ** 2).mean()); proc *= g
xf = int(0.04 * SR)
w = np.zeros(n); w[a0:a1] = 1
w[a0 - xf:a0] = np.linspace(0, 1, xf); w[a1:a1 + xf] = np.linspace(1, 0, xf)
mix = orig * (1 - w[:, None]) + proc * w[:, None]

# 2) cinematic echoes (wet tails added; dry untouched)
bp = butter(2, [180, 6000], "band", fs=SR, output="sos")
for s, e, taps in ECHO:
    i0, i1 = int(s * SR), int(e * SR); seg = mix[i0:i1].copy()
    f = int(0.02 * SR); seg[:f] *= np.linspace(0, 1, f)[:, None]; seg[-f:] *= np.linspace(1, 0, f)[:, None]
    seg = sosfilt(bp, seg, axis=0)
    for k, (d, gn) in enumerate(taps):
        o = i0 + int(d * SR); L = min(len(seg), n - o)
        if L <= 0: continue
        # ping-pong stereo for width
        pan = np.array([1.0, 0.55]) if k % 2 == 0 else np.array([0.55, 1.0])
        mix[o:o + L] += seg[:L] * gn * pan
# 3) SFX
cache = {}
for t, name, db in SFX:
    if name not in cache: cache[name] = rd(os.path.join(ROOT, "sfx", name + ".wav"))
    x = cache[name] * 10 ** (db / 20); o = int(t * SR); L = min(len(x), n - o)
    if L > 0: mix[o:o + L] += x[:L]
# 4) level: static gain so integrated loudness ~ -14 LUFS, then true-peak safe limiter
wavfile.write(os.path.join(ROOT, "mix_pre.wav"), SR, mix.astype(np.float32))
out = subprocess.run(["ffmpeg", "-hide_banner", "-i", os.path.join(ROOT, "mix_pre.wav"), "-af", "ebur128=peak=true", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
I = float([l for l in out.splitlines() if l.strip().startswith("I:")][-1].split()[1])
gain = -14.0 - I
print("integrated", I, "gain", round(gain, 2))
run("ffmpeg", "-v", "error", "-y", "-i", os.path.join(ROOT, "mix_pre.wav"), "-af",
    f"volume={gain:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=disabled", "-c:a", "pcm_f32le", os.path.join(ROOT, "mix_final.wav"))
