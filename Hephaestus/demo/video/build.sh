#!/bin/bash
# usage: build.sh <clips dir> <out.mp4>  - one encoded file per chapter (same size/rate/encoder), then concat -c copy
set -e
CLIPS="$1"; OUT="$2"; ORDER="title morning patient_line labs records close_loop documentation scheduling care_plan engagement chief audit closing"
LIST="$CLIPS/concat.txt"; : > "$LIST"
for c in $ORDER; do
  if [ -f "$CLIPS/$c.png" ]; then  # title and closing cards: a held still (static pages give the recorder no frames)
    HOLD=7; [ "$c" = "closing" ] && HOLD=8
    ffmpeg -loglevel error -y -framerate 30 -i "$CLIPS/$c.png" -vf "format=yuv420p,loop=-1:1,trim=duration=$HOLD,scale=1280:720" \
      -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -an "$CLIPS/$c.tmp.mp4" && mv "$CLIPS/$c.tmp.mp4" "$CLIPS/$c.mp4"
    echo "file '$CLIPS/$c.mp4'" >> "$LIST"; continue
  fi
  [ -f "$CLIPS/$c.webm" ] || { echo "missing $c"; exit 1; }
  ffmpeg -loglevel error -y -i "$CLIPS/$c.webm" -vf "fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p" \
    -c:v libx264 -preset veryfast -crf 20 -an "$CLIPS/$c.tmp.mp4" && mv "$CLIPS/$c.tmp.mp4" "$CLIPS/$c.mp4"
  echo "file '$CLIPS/$c.mp4'" >> "$LIST"
done
ffmpeg -loglevel error -y -f concat -safe 0 -i "$LIST" -c copy "$OUT.tmp.mp4" && mv "$OUT.tmp.mp4" "$OUT"
ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT"
