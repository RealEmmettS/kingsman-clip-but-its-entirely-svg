#!/bin/bash
# All writes go into a new directory, never over the checked drawings or movies.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
action=${1:-help}
project="$root/media/Free Bird - SVG"
reference=${REFERENCE:-"$root/media/Source/Kingsman - The Secret Service - Free Bird Church Scene (4K HDR).mp4"}
review="$root/render/review"
master="Kingsman - Free Bird - Rotoscope 4K.mp4"
if [[ "$reference" != /* ]]; then reference="$root/$reference"; fi
case "$action" in
  trace|calibrate|review|comparisons)
    [[ -f "$reference" ]] || { echo "Set REFERENCE to the matching original HDR MP4." >&2; exit 1; };;
  redraw|player|preview) ;;
  *) echo "Usage: bash scripts/reproduce.sh trace [frame-count] | calibrate | redraw | preview | player | review | comparisons"; exit 2;;
esac
[[ -x build/stills && -x build/trace && -x build/render_svg ]] || bash render/build.sh
mkdir -p work
folder=$(mktemp -d "$root/work/$action.XXXXXXXX")
cd "$folder"
echo "Output directory: $folder"
mkdir artifacts
case "$action" in
  trace|calibrate|review|comparisons) ln -s "$reference" input.mp4;;
esac
for cmd in trace edges loops stills; do ln -s "$root/build/$cmd" "$cmd"; done
if [[ "$action" != trace ]]; then ln -s "$project/Frames" Frames; fi
case "$action" in
  trace)
    count=${2:-11023}
    [[ $count =~ ^[1-9][0-9]*$ ]] && ((count<=11023)) || { echo "Expected 1 to 11023 frames." >&2; exit 2; }
    mkdir Frames
    bash "$review/trace-4k.sh" "$count"
    grep -v '^#' final.trace > quality.csv
    if ((count==11023)); then
      bash "$review/mux-4k.sh"
      ffmpeg -v error -nostdin -i input.mp4 -map 0:a:0 -map_chapters -1 -c copy Surround.m4a
      ffmpeg -v error -nostdin -i input.mp4 -map 0:a:1 -map_chapters -1 -c copy Stereo.m4a
      bash "$review/preview.sh"
    fi
    ;;
  redraw)
    "$root/build/render_svg" Frames 1 0 11023 "${WORKERS:-6}" drawings.csv |
      ffmpeg -v error -nostdin -xerror -f rawvideo -video_size 3840x1608 -pixel_format bgra -framerate 24000/1001 -i - \
      -i "$project/Surround.m4a" -i "$project/Stereo.m4a" -f ffmetadata -i "$root/render/chapters.ffmeta" \
      -map 0:v:0 -map 1:a:0 -map 2:a:0 -map_chapters 3 -c:a copy -disposition:a:0 default -disposition:a:1 0 \
      -vf 'scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p,pad=3840:2160:0:276,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
      -metadata 'title=Kingsman · Free Bird — SVG Rotoscope 4K' -metadata 'comment=11,023 standalone SVG frames. Audio copied from the assembled reference.' \
      -metadata:s:a:0 language=eng -metadata:s:a:1 language=eng -metadata:s:a:0 'handler_name=English 5.1' -metadata:s:a:1 'handler_name=English Stereo' \
      -progress master.progress -stats_period 5 -filter_threads 3 \
      -c:v libx264 -profile:v high -preset veryfast -crf 13 -threads 6 -color_primaries bt709 -color_trc bt709 \
      -colorspace bt709 -color_range tv -g 72 -fps_mode passthrough -video_track_timescale 24000 -movflags +faststart+write_colr "artifacts/$master"
    PYTHONPATH="$root/scripts" python3 - <<'PY'
from render import audit,PROJECT,Path,N,csv
with (PROJECT/'Checks/integrity.csv').open() as f: audit(Path('drawings.csv'),0,N,list(csv.DictReader(f)))
PY
    ;;
  calibrate)
    mkdir samples original
    python3 "$root/render/calibration/samples.py" >samples.log
    PYTHONPATH="$root/render/calibration" python3 - <<'PY'
import subprocess
from samples import test
subprocess.run(['./stills','input.mp4','original','1152',*map(str,test)],check=True)
PY
    python3 "$root/render/calibration/fit.py" >fit.log
    ;;
  preview)
    ln -s "$root/media/Movies/$master" final.mp4
    ln -s "$project/Stereo.m4a" Stereo.m4a
    bash "$review/preview.sh"
    ;;
  player)
    python3 - "$root/render/player.template" <<'PY'
from pathlib import Path
import sys
svg=Path('Frames/02780.svg').read_text()
poster=svg.split('</title>',1)[1].split('</svg>')[0]
Path('Free Bird.svg').write_text(Path(sys.argv[1]).read_text().replace('__POSTER__',poster))
PY
    for f in Playback.mp4 Stereo.m4a Surround.m4a; do ln -s "$project/$f" "$f"; done
    ;;
  review)
    ln -s "$root/media/Movies/$master" "artifacts/$master"
    ./loops Frames > closed-paths.csv
    bash "$review/edges.sh"
    bash "$review/small.sh" input.mp4 sourceQA
    bash "$review/small.sh" "artifacts/$master" movieQA
    python3 "$review/metrics.py"
    ;;
  comparisons)
    mkdir -p checks motion original test
    python3 "$review/sheet.py" contact 2780 5780 9100
    python3 "$review/qa_compare.py"
    python3 "$review/detailmovie.py"
    mv motion/door.mp4 'artifacts/Free Bird - Doorway Comparison.mp4'
    ;;
esac
echo "Finished in $folder"
