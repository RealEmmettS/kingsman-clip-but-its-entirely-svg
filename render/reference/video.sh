#!/bin/bash
set -eu
color="scale=in_color_matrix=bt709:out_range=full,format=gbrp16le,lut3d=hdr.cube,setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc,scale=3840:1608:flags=lanczos:out_color_matrix=bt2020:out_range=tv,format=yuv420p10le,pad=3840:2160:0:276,setsar=1"
timing="settb=1/24000,setpts=N*1001,setsar=1"
ffmpeg -nostdin -v warning -y -i main.mkv -i interior.mp4 -i bridge.mkv -i outside.mp4 -filter_complex "
[0:v]$timing,split=2[ma][mb];
[ma]trim=end_frame=7963[opening];
[mb]trim=start_frame=7963:end_frame=7987,$timing[high];
[1:v]trim=start_frame=6264:end_frame=7067,$timing,split=2[la][lb];
[la]trim=end_frame=24,$color,$timing[low];
[high][low]blend=all_expr='A*(1-N/24)+B*(N/24)':shortest=1,$timing[mix];
[lb]trim=start_frame=24,$timing[room];
[2:v]$timing[entrance];
[3:v]trim=end_frame=2800,crop=1280:536:0:92,decimate=cycle=5,$timing[exterior];
[room][entrance][exterior]concat=n=3:v=1:a=0,$timing,$color[ending];
[opening][mix][ending]concat=n=3:v=1:a=0,$timing,format=p010le[full]" -map '[full]' -an -map_metadata -1 -c:v hevc_videotoolbox -profile:v main10 -tag:v hvc1 -q:v 80 -spatial_aq 1 -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc -color_range tv -r 24000/1001 -g 96 -fps_mode cfr -video_track_timescale 24000 -force_key_frames 'expr:eq(n,2550)+eq(n,7765)+eq(n,8766)' -stats_period 5 -progress video.progress video.mp4
ffprobe -v error -show_entries stream=width,height,duration,nb_frames,bit_rate,color_space,color_transfer,r_frame_rate -of compact video.mp4
