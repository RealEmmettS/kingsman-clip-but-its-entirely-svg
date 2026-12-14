set -euo pipefail
n=${1:-11023}
movie="artifacts/Kingsman - Free Bird - Rotoscope 4K.mp4"
tmp=$(mktemp -d ./fifo.XXXXXX)
mkfifo "$tmp/src" "$tmp/vid"
trap 'rm -f "$tmp/src" "$tmp/vid"; rmdir "$tmp"' EXIT
for label in src vid; do
 if [[ $label = src ]]; then f=input.mp4; fmt=yuv420p10le; else f="$movie"; fmt=yuv420p; fi
 ffmpeg -nostdin -v error -xerror -hwaccel videotoolbox -i "$f" -map 0:v:0 -an -vf "crop=3840:1608:0:276,scale=1536:644:flags=area,format=$fmt,extractplanes=y" -frames:v "$n" -fps_mode passthrough -f rawvideo - >"$tmp/$label" &
 if [[ $label = src ]]; then a=$!; else b=$!; fi
done
./edges "$tmp/src" "$tmp/vid" "$n" >edge-checks.csv
wait "$a"; wait "$b"
