"""Edit decision list. All times are seconds in the ORIGINAL timeline (no re-timing of the source)."""
import textfx as T

PHOTOS = [
    dict(img="martyrs_stencil.jpg", t0=13.80, t1=16.05, cx=540, cy=1450, w=860, h=573, rot=-3, slide=80,
         label="شهداء ألتراس أهلاوي", credit="Flickr · CC BY", focus=(0.5, 0.42)),
    dict(img="stadium.jpg", t0=26.06, t1=27.12, cx=540, cy=1450, w=820, h=590, rot=2, slide=-80,
         label="ملعب بورسعيد", credit="Wikimedia Commons"),
    dict(img="aboutrika_2011.jpg", t0=61.22, t1=63.65, cx=540, cy=1470, w=600, h=760, rot=-2, slide=80,
         label="محمد أبو تريكة | الأهلي ٢٠١١", credit="Wikimedia Commons", focus=(0.5, 0.3), zoom=(1.0, 1.15)),
    dict(img="martyrs_mural_mm.jpg", t0=68.43, t1=71.30, cx=540, cy=1460, w=880, h=587, rot=2, slide=-80,
         label="جدارية شهداء الألتراس | القاهرة", credit="Flickr · CC BY", focus=(0.6, 0.35)),
    dict(img="cairo_feb4_flee.jpg", t0=71.41, t1=73.32, cx=540, cy=1500, w=880, h=600, rot=-2, slide=80,
         label="القاهرة | ٤ فبراير ٢٠١٢ | مواجهات بعد المجزرة", credit="Alisdare Hickson · CC BY-SA", focus=(0.45, 0.5)),
]

KINETIC = [
    dict(text="١ فبراير ٢٠١٢", t0=23.30, t1=24.90, cx=540, cy=1450, size=130, col=T.YELLOW, style="type", tdur=0.9),
    dict(text="خليك للآخر", t0=21.47, t1=23.10, cx=540, cy=1450, size=60, col=T.WHITE, style="pop", box=(235, 30, 45, 235), stroke=0),
    dict(text="المرعب", t0=45.43, t1=50.10, cx=540, cy=1450, size=200, col=T.RED, style="slam", glow=(255, 0, 20), shake=True),
]

COUNTERS = [
    dict(to=72, t0=11.03, t1=13.70, cx=540, cy=1420, dur=0.55, sub="شاب", sub_t=11.41),
    dict(to=74, t0=66.73, t1=68.35, cx=540, cy=1420, dur=0.45, sub="قتيل", sub_t=67.27),
]

# (time, sfx-name, gain dB)
SFX = [
    (0.15, "whoosh_short", -13), (10.55, "glitch", -9), (10.80, "flash", -11), (11.03, "impact", -6),
    (13.72, "whoosh", -17), (13.80, "shutter", -10),
    (19.16, "lock", -8), (19.10, "whoosh", -17), (20.30, "glitch", -15),
    (21.47, "ui", -15),
    (23.30, "whoosh_short", -17),
    (24.95, "whoosh", -15), (25.25, "ui", -17),
    (26.06, "shutter", -10),
    (27.15, "whoosh_short", -15), (28.08, "whoosh_short", -15), (27.62, "click", -16),
    (28.95, "whoosh_long", -15), (29.00, "glitch", -16), (30.47, "click", -14), (35.45, "click", -14),
    (35.98, "whistle", -15), (37.88, "impact", -8),
    (38.66, "whoosh", -17), (38.70, "glitch", -17), (40.10, "whoosh_long", -14),
    (41.96, "riser", -13), (43.96, "impact", -6),
    (45.40, "deephit", -6), (45.40, "flash", -15), (45.40, "atmos", -16),
    (46.30, "heartbeat", -13), (47.30, "heartbeat", -12), (48.30, "heartbeat", -13), (49.30, "heartbeat", -12),
    (50.15, "glitch", -16), (50.20, "whoosh_long", -14),
    (52.60, "ui", -14), (54.88, "lock", -6), (54.90, "impact", -11),
    (55.68, "click", -12), (56.80, "click_low", -12),
    (57.62, "deephit", -8), (58.60, "heartbeat", -13), (59.60, "heartbeat", -13),
    (61.05, "flash", -16), (61.22, "shutter", -10),
    (63.92, "riser_short", -14), (65.55, "impact", -4),
    (66.73, "impact", -6), (67.27, "deephit", -11),
    (68.43, "shutter", -10),
    (71.41, "shutter", -12), (72.90, "stamp", -4),
    (73.30, "glitch", -15), (74.88, "whoosh_short", -14), (76.72, "impact", -10),
    (77.72, "ui", -12), (77.70, "whoosh_short", -17), (79.22, "whoosh_short", -16), (79.55, "click", -10),
    (81.10, "shutter", -12), (84.40, "shutter", -12), (87.30, "impact", -8), (89.00, "whoosh", -14),
]
# typewriter ticks for typed text
for i in range(14):
    SFX.append((23.30 + i * 0.9 / 14, "type", -22))
for i in range(12):
    SFX.append((0.60 + i * 1.0 / 12, "type", -24))

# cinematic echo on voice moments: (start, end, [(delay_s, gain)...])
ECHO = [
    (11.00, 16.05, [(0.19, 0.42), (0.38, 0.26), (0.57, 0.15), (0.76, 0.08)]),   # opening sentence
    (54.42, 55.50, [(0.17, 0.35), (0.34, 0.2), (0.51, 0.1)]),                    # الأبواب كانت مسكّرة
    (65.50, 65.95, [(0.16, 0.4), (0.32, 0.25), (0.48, 0.13)]),                   # حرب
    (66.70, 68.18, [(0.17, 0.35), (0.34, 0.2), (0.51, 0.1)]),                    # ٧٤ قتيل
    (68.80, 69.35, [(0.16, 0.35), (0.32, 0.2)]),                                 # ٧٢
    (72.20, 73.25, [(0.17, 0.3), (0.34, 0.16)]),                                 # كله انلغى
]
