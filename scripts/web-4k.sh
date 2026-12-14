#!/bin/bash
# Draw twice from the paths to make a self-contained 4K file for the web.
set -euo pipefail
cd "$(dirname "$0")/.."
dir='media/Free Bird - SVG'
base=work/web-4k
out="media/Web/Free Bird - 4K.mp4"
mkdir -p "$base" media/Web
[[ ! -e "$out" ]] || { echo "File exists: $out" >&2; exit 1; }
[[ -x build/render_svg ]] || bash render/build.sh
for pass in 1 2; do
  if [[ $pass == 1 && -s "$base/first-pass.ok" ]]; then continue; fi
  echo "4K pass $pass"
  rate=(-b:v 35000k -maxrate 65000k -bufsize 120000k)
  if [[ $pass == 2 ]]; then
    # Fine screen texture peaks in the overhead shot. Reserve extra capacity
    # here while keeping the whole film small enough for a single download.
    rate=(-b:v 36400k -maxrate 120000k -bufsize 180000k -x264-params 'zones=4543,4815,b=1.16')
  fi
  build/render_svg "$dir/Frames" 1 0 11023 3 "$base/$pass.csv" 2>"$base/$pass.draw" |
    ffmpeg -y -xerror -v warning -nostdin -filter_threads 3 -f rawvideo -video_size 3840x1608 -pixel_format bgra \
    -framerate 24000/1001 -i pipe:0 -an -vf 'scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p,pad=3840:2160:0:276,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
    -c:v libx264 -preset medium -threads 5 -profile:v high -g 72 -pix_fmt yuv420p \
    "${rate[@]}" -pass "$pass" -passlogfile "$base/film" \
    -color_range tv -color_primaries bt709 -color_trc bt709 -colorspace bt709 -fps_mode passthrough \
    -stats_period 5 -progress "$base/$pass.progress" -video_track_timescale 24000 -movflags +write_colr "$base/$pass.mp4" 2>"$base/$pass.encode"
  python3 - "$base/$pass.csv" <<'PY'
import sys
sys.path.insert(0,"scripts")
from render import audit,PROJECT,N,Path,csv
with (PROJECT/'Checks/integrity.csv').open() as f:
    audit(Path(sys.argv[1]),0,N,list(csv.DictReader(f)))
PY
  if [[ $pass == 1 ]]; then echo ok > "$base/first-pass.ok"; fi
done
cmp "$base/1.csv" "$base/2.csv"
# The stereo AAC track is first to support browsers with no channel selector.
ffmpeg -nostdin -xerror -v warning -y -i "$base/2.mp4" -i "$dir/Stereo.m4a" -i "$dir/Surround.m4a" -f ffmetadata -i render/chapters.ffmeta \
  -map 0:v:0 -map 1:a:0 -map 2:a:0 -map_chapters 3 -c copy -tag:v avc1 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
  -metadata title="Free Bird · Kingsman in SVG · 4K" -metadata comment="Rendered from 11,023 standalone SVG drawings." \
  -metadata:s:a:0 language=eng -metadata:s:a:1 language=eng -metadata:s:a:0 'handler_name=English Stereo' \
  -metadata:s:a:1 'handler_name=English 5.1' -disposition:a:0 default -disposition:a:1 0 \
  -video_track_timescale 24000 -movflags +write_colr+faststart "$base/ready.mp4"
[[ "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$base/ready.mp4")" == "11023" ]]
[[ "$(ffprobe -v error -select_streams v -show_entries stream=color_space,color_transfer,color_primaries -of csv=p=0 "$base/ready.mp4")" == "bt709,bt709,bt709" ]]
[[ $(wc -c < "$base/ready.mp4") -lt 2147483648 ]]
mv "$base/ready.mp4" "$out"
echo "Complete $out"
