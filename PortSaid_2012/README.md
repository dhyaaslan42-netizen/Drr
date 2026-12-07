# مجزرة بورسعيد ٢٠١٢ · Reel (Instagram, 9:16)

**Final video:** [`PortSaid_2012_Reel_FINAL.mp4`](PortSaid_2012_Reel_FINAL.mp4) (stored with Git LFS)

**Cover / thumbnail:** [`PortSaid_2012_Thumbnail.jpg`](PortSaid_2012_Thumbnail.jpg), 1080×1920. The headline sits inside the centre 3:4 area so it still reads in the profile grid. It uses an unedited frame of you at 21.15 s (alternative: [`PortSaid_2012_Thumbnail_alt.jpg`](PortSaid_2012_Thumbnail_alt.jpg), frame at 60.15 s) and the martyrs stencil photo (Flickr 6939039308, CC BY).

| | |
|---|---|
| Resolution | 1080 × 1920 (same as the original) |
| Frame rate | 30 fps (same as the original), 2723 frames, 90.77 s (same as the original) |
| Video | H.264 High, CRF 14, preset slow, yuv420p, BT.709 |
| Audio | AAC-LC 320 kb/s, 48 kHz stereo, −14 LUFS integrated, −1.4 dBTP peak |

## What was done

- **Original footage untouched:** no crop, scale, re-timing, background change or face change. Every graphic is an overlay on top of the original frames, and the frame count and duration are identical to the source.
- **Your music untouched:** the chant intro and outro and the music bed under your voice stay in place. No music was added or replaced.
- **Voice processing:** applied only to the speech section (10.75–81.10 s) so the intro and outro music isn't affected. The chain is a high-pass at 70 Hz, light denoise (6 dB), a small mud cut, a presence boost, de-essing and gentle 2.2:1 compression. The processed section is loudness-matched to the original so the voice/music balance doesn't jump. Your music is mixed into the same track as your voice, so heavy noise removal or voice isolation would damage it, and the processing was kept light for that reason.
- **Cinematic echo:** on the first sentence («٧٢ شاب…») and on «الأبواب كانت مسكّرة», «حرب», «٧٤ قتيل», «٧٢» and «كله انلغى».
- **Sound effects:** procedurally synthesised (whoosh, camera shutter, impacts, deep hits, risers, glitch, UI clicks, typewriter, heartbeat, referee whistle, stamp, lock). They are timed to the visuals and mixed under the voice.
- **Captions:** word by word. Each word appears only after it is spoken, with timings taken from speech recognition and line onsets refined from the audio energy. The wording follows your script.
- **3D stadium sequence:** an illustrative animation of the stands, the crowds (1 dot ≈ 11 people), the pitch invasion, the run to the exits, the locked gates and the security. On your request it carries no on-screen "reconstruction" label. It is an animated model built from witness accounts, not footage.

## Words that may differ from what is spoken (please check)
The captions follow the script you supplied. Speech recognition heard a few words differently, so please confirm these:
«كانوا المشجعين» (heard «كان المشجعين»), «تتابعني لقصص» (heard «بقصص»), «والأمن واقف… وما تدخّل».

## Photo credits

The order follows when each photo appears in the video.

| Time | Photo | Source / licence |
|---|---|---|
| 13.8 s | Ultras martyrs stencils, Cairo | Flickr photo 6939039308 · CC BY |
| 24.9 s | Egypt relief location map (north) | Wikimedia Commons («Egypt relief location map north.jpg») |
| 26.1 s | Port Said (Al-Masry) Stadium | Wikimedia Commons («ستاد النادي المصري.jpg») |
| 61.2 s | Mohamed Aboutrika, 2011 | Wikimedia Commons («Aboutrika2011.jpg») |
| 68.4 s | Ultras martyrs mural, Cairo | Flickr photo 6813121817 · CC BY |
| 71.4 s | Cairo, 4 Feb 2012, crowd fleeing tear gas | Alisdare Hickson · Wikimedia Commons (7619567128) · CC BY-SA |
| 81.1 s | Port Said, 3 Feb 2012 protest «أين حق الشهداء؟» | Flickr photo 6813335455 · **CC BY-NC-ND** (non-commercial) |
| 84.4 s | Ultras martyrs stencils, Cairo | Flickr photo 6938895542 · CC BY |

Flickr pages: `https://www.flickr.com/photo.gne?id=<id>`. Please confirm each licence on its source page before publishing. If the account is monetised, replace the CC BY-NC-ND photo.

**Unavailable:** real video footage of the match night. YouTube and news archives couldn't be reached from the editing environment, and broadcast footage is copyrighted. The night itself is shown with the 3D sequence instead.

## Contents
- `PortSaid_2012_Reel_FINAL.mp4`: the final export
- `project/tools/`: the edit as code (`timeline.py` is the edit decision list; `render.py` the compositor; `recon.py` the 3D model; `audio.py` the mix; `sfx.py` the SFX synthesiser; `captions.py` the caption timing)
- `project/assets/`: the photos used
- `project/sfx/`: the generated sound effects
- `project/captions.json`: word-level caption timings
