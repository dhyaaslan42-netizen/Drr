"""Build word-level caption timeline: corrected wording (user's script) mapped onto whisper word timings."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
W = [w for s in json.load(open(os.path.join(HERE, "..", "words.json"))) if 10.5 < s["start"] < 81.2 for w in s["words"]]
# corrected tokens per whisper segment. '+' merges whisper tokens; '/a:b' splits one token into two at fraction
SEG = [
 "٧٢|شاب|طلعوا|يحضروا|مباراة…|وما|رجعوا|على|بيوتهم",
 "والسؤال|اللي|لليوم|ما|إله|إجابة|مريحة",
 "مين|اللي|سكّر|عليهم|البواب؟",
 "خليك|معي|لآخر|الفيديو",
 "١|فبراير|عام|٢٠١٢|ملعب|بورسعيد",
 "المصري|ضد|الأهلي،|حوالي|١٢٠٠|مشجع|أهلاوي|بمدرّج|واحد",
 "وقدّامهم|أكثر|من|١٣ ألف|مشجع|مصراوي",
 "الصافرة|الأخيرة",
 "المصري|فاز|+٣–١",
 "وبعدها|بثواني",
 "الآلاف|نزلوا|على|الملعب",
 "بس|ما|راحوا|يحتفلوا…",
 "راحوا|لمدرّجات|الأهلي",
 "والمرعب|مش|الهجوم|بحد|ذاته…",
 "المرعب|اللي|صار|لما|/حاولوا:يهربوا",
 "المشجعين|ركضوا|على|المخارج",
 "وشهود|قالوا|إنه|الأبواب|كانت|مسكّرة",
 "والأمن|واقف",
 "وما|+تدخّل",
 "ناس|انضربت",
 "وناس|اندعس|عليها|بسبب|التدافع",
 "وأبو|تريكة|وصف|اللي|صار|وقال",
 "هاي|مش|مباراة…",
 "هاي|حرب",
 "والحصيلة|٧٤|قتيل",
 "منهم|٧٢|من|جماهير|الأهلي",
 "والدوري|المصري|كله|انلغى",
 "برأيك|المسؤول",
 "كانوا|المشجعين|ولا|في|حدا|أكبر؟",
 "اكتبها|بالكومنتات",
 "ولا|تنسى|تتابعني|لقصص|ثانية",
]
# Whisper segment word counts (same order)
import itertools
segs = [s for s in json.load(open(os.path.join(HERE, "..", "words.json"))) if 10.5 < s["start"] < 81.2]
assert len(segs) == len(SEG), (len(segs), len(SEG))
LINES = []
for s, spec in zip(segs, SEG):
    ws = s["words"]; toks = spec.split("|"); out = []; i = 0
    for tk in toks:
        if tk.startswith("+"):      # merge rest of whisper words into this token
            out.append([tk[1:], ws[i]["s"], ws[-1]["e"]]); i = len(ws)
        elif tk.startswith("/"):    # split one whisper word into two tokens
            a, b = tk[1:].split(":"); w = ws[i]; m = w["s"] + (w["e"] - w["s"]) * 0.45
            out += [[a, w["s"], m], [b, m, w["e"]]]; i += 1
        else:
            out.append([tk, ws[i]["s"], ws[i]["e"]]); i += 1
    assert i == len(ws), (spec, [w["w"] for w in ws])
    LINES.append({"start": out[0][1], "end": out[-1][2], "words": out})
# hard fixes for whisper boundary quirks
LINES[0]["words"][0][1] = 10.86
if __name__ == "__main__":
    for l in LINES:
        print(f'{l["start"]:6.2f}-{l["end"]:6.2f}', " ".join(w[0] for w in l["words"]))
    json.dump(LINES, open(os.path.join(HERE, "..", "captions.json"), "w"), ensure_ascii=False, indent=1)

def refine():
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import butter, sosfilt
    sr, a = wavfile.read(os.path.join(HERE, "..", "orig.wav"))
    a = a.astype(np.float64).mean(1)
    v = sosfilt(butter(4, [250, 4000], "band", fs=sr, output="sos"), a)
    hop = sr // 100
    e = np.sqrt(np.convolve(v ** 2, np.ones(hop) / hop, "same")[::hop]); db = 20 * np.log10(e + 1e-9)
    for l in LINES:
        s = l["start"]; i0 = int(s * 100)
        win = db[i0:i0 + 50]
        lo = win[:25].min(); j = int(np.argmin(win[:25]))
        # onset: first frame after the minimum rising 10 dB above it
        k = next((j + q for q, x in enumerate(win[j:]) if x > lo + 10), 0)
        on = s + k / 100.0
        w0 = l["words"][0]
        if on < w0[2] - 0.08:
            w0[1] = on; l["start"] = on
    return LINES

if __name__ == "__main__":
    refine()
    for l in LINES:
        print(f'{l["start"]:6.2f}', l["words"][0][0])
    json.dump(LINES, open(os.path.join(HERE, "..", "captions.json"), "w"), ensure_ascii=False, indent=1)
