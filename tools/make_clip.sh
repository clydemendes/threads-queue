#!/bin/zsh
# Cut a short Threads clip from a finished video: 1080x1920, 30 fps, H.264 + AAC,
# with soft audio fades so the voice doesn't click at the cut.
# usage: tools/make_clip.sh <video.mp4> <start_seconds> <length_seconds> <out.mp4>
set -e
src="$1"; ss="$2"; len="$3"; out="$4"
fo=$(python3 -c "print(max(0.0, $len - 0.3))")
ffmpeg -v error -y -ss "$ss" -t "$len" -i "$src" \
  -vf "scale=1080:1920:flags=lanczos,fps=30,format=yuv420p" \
  -af "afade=t=in:d=0.12,afade=t=out:st=$fo:d=0.3" \
  -c:v libx264 -preset slow -crf 19 -profile:v high -c:a aac -b:a 128k -ar 44100 \
  -movflags +faststart "$out"
echo "wrote $out"
