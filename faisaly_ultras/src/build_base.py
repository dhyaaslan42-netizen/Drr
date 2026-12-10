"""Cut every segment of the EDL frame-exactly from the sources into one 1080x1920/30p plate (no graphics)."""
import os, subprocess
from common import *

os.makedirs(WORK, exist_ok=True)
parts = []
for i, (t0, t1, src, sin, kind) in enumerate(SEGMENTS):
    n = round(t1 * FPS) - round(t0 * FPS)
    out = f'{WORK}/seg{i:02d}.mp4'
    enc = ['-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '10', '-g', '15', '-pix_fmt', 'yuv420p', '-frames:v', str(n), out]
    if src == 'black':
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=black:s={W}x{H}:r={FPS}'] + enc
    else:
        ss = t0 if src == 'A' else sin
        if src == 'A':
            vf = f'fps={FPS},scale={W}:{H}:flags=lanczos'
        elif src == 'b2':  # screen recording of a reel: drop the app frame and the reels badge
            vf = f'crop=640:1138:50:142,scale={W}:{H}:flags=lanczos,unsharp=5:5:0.6,fps={FPS}'
        else:
            vf = f'scale={W}:{H}:flags=lanczos,unsharp=5:5:0.7,fps={FPS}'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{ss:.3f}', '-i', SOURCES[src], '-vf', vf] + enc
    subprocess.run(cmd, check=True)
    got = int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                              'stream=nb_read_frames', '-of', 'csv=p=0', out], capture_output=True, text=True).stdout)
    assert got == n, (i, got, n)
    parts.append(out)
    print(i, kind, n)

with open(f'{WORK}/list.txt', 'w') as f:
    f.writelines(f"file '{p}'\n" for p in parts)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{WORK}/list.txt', '-c', 'copy',
                f'{WORK}/base.mp4'], check=True)
print('base ok')
