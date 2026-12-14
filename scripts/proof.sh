#!/bin/bash
# Independent redraw vs the supplied 4K release, decoded frame by frame.
set -euo pipefail
cd "$(dirname "$0")/.."
frames='media/Free Bird - SVG/Frames'
target="media/Movies/Kingsman - Free Bird - Rotoscope 4K.mp4"
[[ -x build/render_svg ]] || bash render/build.sh
mkdir -p work/proof
build/render_svg "$frames" 1 0 11023 "${WORKERS:-6}" work/proof/drawings.csv 2>work/proof/drawing.log |
 ffmpeg -nostdin -y -v info -xerror -nostats -f rawvideo -video_size 3840x1608 -pixel_format bgra -framerate 24000/1001 -i - -threads 4 -i "$target" \
  -filter_complex_threads 5 -filter_complex '[0:v]scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p,pad=3840:2160:0:276,setsar=1[ref];[1:v:0][ref]psnr=stats_file=work/proof/psnr.txt:shortest=1:repeatlast=0[check]' \
  -an -map '[check]' -fps_mode passthrough -progress work/proof/progress -f null - 2>work/proof/ffmpeg.log
python3 scripts/index.py work/proof
tail -2 work/proof/ffmpeg.log
