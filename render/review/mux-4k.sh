#!/bin/bash
set -euo pipefail
name="artifacts/Kingsman - Free Bird - Rotoscope 4K.mp4"
ffmpeg -nostdin -v error -y -i final.mp4 -i input.mp4 -map 0:v:0 -map 1:a:0 -map 1:a:1 -map_chapters 1 -c copy -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -metadata 'title=Kingsman · Free Bird — Rotoscope' -metadata 'comment=11,023 individually traced vector frames. Original audio from the supplied clip.' -metadata:s:a:0 language=eng -metadata:s:a:1 language=eng -metadata:s:a:0 'handler_name=English 5.1' -metadata:s:a:1 'handler_name=English Stereo' -disposition:a:0 default -disposition:a:1 0 -tag:v avc1 -video_track_timescale 24000 -movflags +faststart+write_colr "$name"
test "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$name")" = 11023
