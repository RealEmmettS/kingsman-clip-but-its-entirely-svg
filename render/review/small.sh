#!/bin/bash
set -eu
ffmpeg -nostdin -loglevel error -xerror -y -hwaccel videotoolbox -i "$1" -an -map 0:v:0 -vf 'crop=3840:1608:0:276,scale=384:160:flags=area,format=yuv420p10le,extractplanes=y' -fps_mode passthrough -progress "$2.progress" -f rawvideo "$2.luma"
test $(stat -f %z "$2.luma") -eq $((384*160*2*11023))
