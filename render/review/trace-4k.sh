#!/bin/bash
set -euo pipefail
count=${1:-11023}
ffmpeg -v error -nostdin -hwaccel videotoolbox -i input.mp4 -an -vf 'crop=3840:1608:0:276,scale=1536:644:flags=area,format=yuv420p10le' -frames:v "$count" -fps_mode passthrough -f rawvideo - 2>final.decode | ./trace "$count" 3840 "${WORKERS:-9}" 0 Frames 2>final.trace | ffmpeg -v warning -nostdin -y -f rawvideo -video_size 3840x1608 -pixel_format bgra -framerate 24000/1001 -i - -an -vf 'scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p,pad=3840:2160:0:276,setsar=1' -c:v libx264 -profile:v high -preset veryfast -crf 13 -threads 6 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -g 72 -fps_mode passthrough -video_track_timescale 24000 -stats_period 4 -progress final.progress final.mp4 2>final.enc
ffprobe -v error -show_entries stream=nb_frames,codec_name,avg_frame_rate,width,height,duration -of compact final.mp4 >production.log
grep -q "nb_frames=$count" production.log
