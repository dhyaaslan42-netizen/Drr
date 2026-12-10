#!/usr/bin/env bash
# Voice cleanup -> mix -> final mux. Usage: finish.sh <original.mov> <work_dir> <out.mp4>
set -euo pipefail
ORIG=$1; WORK=$2; OUT=$3
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$WORK/audio"
ffmpeg -v error -y -i "$ORIG" -vn -ac 1 -ar 48000 -af "highpass=f=80,lowpass=f=15000,afftdn=nr=14:nf=-42:tn=1,\
agate=threshold=0.012:ratio=2.5:attack=5:release=180:range=0.35,equalizer=f=220:t=q:w=1.2:g=-3,\
equalizer=f=450:t=q:w=1.5:g=-1.5,equalizer=f=3200:t=q:w=1.4:g=3,equalizer=f=110:t=q:w=1:g=1.5,deesser=i=0.35,\
acompressor=threshold=-24dB:ratio=3.5:attack=8:release=120:makeup=4,loudnorm=I=-16:TP=-2:LRA=7,alimiter=limit=0.89" \
  "$WORK/voice_clean.wav"
MUSIC_TRACK="${MUSIC_TRACK:-$HERE/../assets/music_tyops_emotional_dramatic_theme.mp3}" python3 "$HERE/audio.py" "$WORK/voice_clean.wav" "$WORK/audio"
printf "file '%s'\n" "$WORK"/part0.mp4 "$WORK"/part1.mp4 "$WORK"/part2.mp4 "$WORK"/part3.mp4 > "$WORK/parts.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$WORK/parts.txt" -i "$WORK/audio/mix.wav" -map 0:v -map 1:a \
  -c:v copy -af "volume=0.9dB,alimiter=limit=0.891:level=false,aresample=48000" -c:a aac -b:a 320k \
  -movflags +faststart -shortest "$OUT"
