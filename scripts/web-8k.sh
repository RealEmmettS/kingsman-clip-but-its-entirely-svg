#!/bin/bash
# Draw a separate 8K edition sized for a single release download.
set -euo pipefail
cd "$(dirname "$0")/.."
dir='media/Free Bird - SVG'
base=work/web-8k
out="media/Web/Free Bird - 8K.mp4"
mkdir -p "$base" media/Web
[[ ! -e "$out" ]] || { echo "File exists: $out" >&2; exit 1; }
[[ -x build/render_svg ]] || bash render/build.sh
draw_base() {
    build/render_svg "$dir/Frames" 2 0 11023 4 "$base/web.csv" 2>"$base/web.draw" |
     ffmpeg -nostdin -y -xerror -v warning -filter_threads 4 -f rawvideo -video_size 7680x3216 -pixel_format bgra \
     -framerate 24000/1001 -i pipe:0 -i "$dir/Stereo.m4a" -i "$dir/Surround.m4a" -f ffmetadata -i render/chapters.ffmeta \
     -map 0:v:0 -map 1:a:0 -map 2:a:0 -map_chapters 3 -c:a copy \
     -vf 'scale=out_color_matrix=bt709:out_range=tv:flags=bicubic,format=yuv420p10le,pad=7680:4320:0:552,setsar=1,format=p010le,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
     -c:v hevc_videotoolbox -profile:v main10 -pix_fmt p010le -b:v "${WEB_8K_RATE:-34500k}" -maxrate 65000k -bufsize 130000k -g 72 -tag:v hvc1 \
     -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -fps_mode passthrough \
     -metadata title="Free Bird · Kingsman in SVG · 8K" -metadata comment="Rendered from 11,023 standalone SVG drawings." \
     -metadata:s:a:0 language=eng -metadata:s:a:1 language=eng -metadata:s:a:0 'handler_name=English Stereo' \
     -metadata:s:a:1 'handler_name=English 5.1' -disposition:a:0 default -disposition:a:1 0 \
     -stats_period 5 -progress "$base/web.progress" -movflags +faststart+write_colr -video_track_timescale 24000 "$base/ready.mp4" 2>"$base/web.encode"
    PYTHONPATH=scripts python3 - "$base/web.csv" "$base/ready.mp4" <<'PY'
import sys
from render import audit,PROJECT,N,Path,csv,verify_video
with (PROJECT/'Checks/integrity.csv').open() as f:
    audit(Path(sys.argv[1]),0,N,list(csv.DictReader(f)))
verify_video(Path(sys.argv[2]),2,N)
PY
    mv "$base/ready.mp4" "$base/base.mp4"
}

if [[ ! -f "$base/base.mp4" ]]; then
    draw_base
fi
python3 scripts/refine_web8.py
