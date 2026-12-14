#!/bin/bash
set -euo pipefail
ffmpeg -nostdin -v error -y -hwaccel videotoolbox -i final.mp4 -i Stereo.m4a -map 0:v:0 -map 1:a:0 -map_metadata -1 -map_chapters -1 -vf 'crop=3840:1608:0:276,scale=1920:804:flags=area,setsar=1,format=yuv420p' -c:v libx264 -preset veryfast -crf 14 -threads 8 -g 48 -c:a copy -tag:v avc1 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -movflags +faststart+write_colr -fps_mode passthrough -video_track_timescale 24000 -progress proxy.progress Playback.mp4
test "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 Playback.mp4)" = 11023
ffprobe -v error -show_entries stream=width,height,nb_frames,duration,avg_frame_rate,bit_rate -of compact Playback.mp4
