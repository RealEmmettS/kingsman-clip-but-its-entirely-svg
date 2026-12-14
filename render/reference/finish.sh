#!/bin/bash
set -eu
cat > cuts.ffconcat <<'EOF'
ffconcat version 1.0
file video.mp4
outpoint 365.615250
duration 365.615250
file clip.mp4
duration 4.004000
file video.mp4
inpoint 369.619250
EOF
ffmpeg -v error -y -f concat -i cuts.ffconcat -c:v copy -tag:v hvc1 -video_track_timescale 24000 polished.mp4
ffprobe -loglevel error -show_entries stream=duration,nb_frames,avg_frame_rate -of compact polished.mp4
ffprobe -v error -select_streams v:0 -show_entries packet=pts,dts,duration -of csv=p=0 polished.mp4 | python3 -c 'import sys
for i,line in enumerate(sys.stdin):
 a,b,d=map(int,line.strip().split(","))
 assert a==b==i*1001 and d==1001,(i,a,b,d)
assert i==11022
print("Verified all video packet timestamps.")'
sed 's/video\.mp4/polished.mp4/g' mux.sh > muxpolished.sh
bash muxpolished.sh
file=(../outputs/*.mp4)
./native "$file" >native-final.log 2>&1
ffmpeg -nostdin -v error -xerror -hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld -i "$file" -map 0:v:0 -map 0:a -f null - -progress final.progress -stats_period 4 >final.log 2>&1
tail -12 final.progress
