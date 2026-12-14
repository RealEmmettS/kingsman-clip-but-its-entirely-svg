#!/bin/bash
set -eu
file="Kingsman - The Secret Service - Free Bird Church Scene (4K HDR).mp4"
cat > chapters.txt <<'META'
;FFMETADATA1
title=Kingsman: The Secret Service — Free Bird Church Scene
comment=The church sequence, from the Kentucky establishing shot through the last exterior shot. The main scene is from a 2160p HDR source with 5.1 surround. The closing material uses HD and SD sources with stereo sound.
[CHAPTER]
TIMEBASE=1/24000
START=0
END=2552550
title=Kentucky
[CHAPTER]
TIMEBASE=1/24000
START=2552550
END=7772765
title=Free Bird
[CHAPTER]
TIMEBASE=1/24000
START=7772765
END=8774766
title=Aftermath
[CHAPTER]
TIMEBASE=1/24000
START=8774766
END=11034023
title=Outside the Church
META
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 polished.mp4)" = "11023"
ffmpeg -v warning -y -i polished.mp4 -i audio6.m4a -i audio2.m4a -i chapters.txt -map 0:v:0 -map 1:a:0 -map 2:a:0 -map_chapters 3 -map_metadata 3 -metadata:s:a:0 'language=eng' -metadata:s:a:1 'language=eng' -metadata:s:a:0 'handler_name=English 5.1' -metadata:s:a:1 'handler_name=English Stereo' -disposition:a:0 default -disposition:a:1 0 -c copy -tag:v hvc1 -movflags +faststart -video_track_timescale 24000 "../outputs/$file"
ffprobe -v error -show_entries format=duration,size:stream=index,codec_name,codec_tag_string,width,height,color_transfer,color_primaries,color_space,pix_fmt,avg_frame_rate,duration,nb_frames,channel_layout:chapter=start_time,end_time:chapter_tags=title -of compact "../outputs/$file"
