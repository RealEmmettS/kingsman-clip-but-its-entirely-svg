#!/bin/bash
set -eu
ffmpeg -v error -y -i door.mp4 -i outside.mp4 -filter_complex "
[0:v]trim=start_frame=687:end_frame=705,select='not(eq(n,3))',settb=1/24000,setpts=N*1001,crop=842:352:6:62,scale=1280:536:flags=lanczos,setsar=1,format=yuv420p,lutyuv=y='(val-16)*1.10+16':u='(val-128)*1.135+128':v='(val-128)*1.16+128',unsharp=5:5:0.41:3:3:0.0[door];
[1:v]trim=end_frame=1,crop=1280:536:0:92,setsar=1,format=yuv420p[edge];
[door][edge]blend=all_expr='A+(B-A)*clip(max((0.058-X/W)*60,(X/W-0.947)*60),0,1)*clip(min((Y/H-0.40)*18,(0.692-Y/H)*18),0,1)':repeatlast=1,settb=1/24000,setpts=N*1001[p]" -map '[p]' -an -c:v ffv1 -r 24000/1001 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv matched.mkv
color="scale=in_color_matrix=bt709:out_range=full,format=gbrp16le,lut3d=hdr.cube,setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc,scale=3840:1608:flags=lanczos:out_color_matrix=bt2020:out_range=tv,format=yuv420p10le,pad=3840:2160:0:276,setsar=1"
timing="settb=1/24000,setpts=N*1001,setsar=1"
ffmpeg -nostdin -v error -y -i matched.mkv -i outside.mp4 -filter_complex "
[0:v]$timing[bridge];
[1:v]trim=end_frame=120,crop=1280:536:0:92,decimate=cycle=5,$timing[ext];
[bridge][ext]concat=n=2:v=1:a=0,$timing,$color,$timing,format=p010le[full]" -map '[full]' -frames:v 96 -an -map_metadata -1 -c:v hevc_videotoolbox -profile:v main10 -tag:v hvc1 -q:v 80 -spatial_aq 1 -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc -color_range tv -r 24000/1001 -g 96 -fps_mode cfr -video_track_timescale 24000 clip.mp4
for f in video.mp4 clip.mp4; do ffprobe -v error -show_entries stream=extradata_hash,nb_frames -show_data_hash sha256 "$f"; done
