#!/usr/bin/env python3
"""Render a complete 9:16 picture with a fixed SVG matte. Audio stays untouched."""
import argparse,csv,json,subprocess as sp
from render import ROOT,PROJECT,FRAMES,BINARY,N,audit,probe
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('size',choices=['4K','8K'])
    p.add_argument('--sample',action='store_true',help='Render a short, silent doorway test instead')
    p.add_argument('--software',action='store_true',help='Use libx265 instead of VideoToolbox for portrait 8K')
    a=p.parse_args()
    scale=1 if a.size=='4K' else 2
    width,height,active=2160*scale,3840*scale,904*scale
    top=(height-active)//2
    first,count=(9095,24) if a.sample else (0,N)
    tmp=ROOT/'work'/('portrait-'+a.size+('-test' if a.sample else ''))
    tmp.mkdir(exist_ok=True,parents=True)
    out=(tmp/'sample.mp4') if a.sample else (ROOT/f'media/Movies/Kingsman - Free Bird - Rotoscope {a.size} Portrait.mp4')
    out.parent.mkdir(exist_ok=True,parents=True)
    if not a.sample and out.exists(): raise FileExistsError(out)
    if not BINARY.exists(): sp.run(['bash',str(ROOT/'render/build.sh')],check=True)
    # Rasterize the matte once, outside the frame reader. No movie is used as input.
    matte=tmp/'matte.png'
    sp.run(['sips','-s','format','png','-z',str(height),str(width),str(ROOT/'render/portrait-matte.svg'),'--out',str(matte)],check=True)
    fmt='yuv420p' if scale==1 else 'yuv420p10le'
    color='scale=out_color_matrix=bt709:out_range=tv:flags=bicubic,format='+fmt+',setsar=1'
    # Both input surfaces share chroma alignment and the same exact time base.
    vfilter=f'[1:v]{color},loop=loop=-1:size=1:start=0,settb=1/24000,setpts=N*1001[bg];[0:v]{color},settb=1/24000,setpts=N*1001[fg];[bg][fg]overlay=x=0:y={top}:format={"yuv420" if scale==1 else "yuv420p10"}:shortest=1:eof_action=endall,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709[v]'
    if scale==1:
        codec=['-c:v','libx264','-crf','13','-threads','4','-preset','veryfast','-profile:v','high','-tag:v','avc1']
    elif a.software:
        codec=['-c:v','libx265','-crf','15','-preset','veryfast','-x265-params','frame-threads=2:pools=7:rc-lookahead=5:bframes=2:ref=2:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited','-tag:v','hvc1']
    else:
        codec=['-c:v','hevc_videotoolbox','-profile:v','main10','-pix_fmt','p010le','-b:v','29500k','-maxrate','48000k','-bufsize','96000k','-tag:v','hvc1']
    table=tmp/'drawings.csv'
    draw=[str(BINARY),str(FRAMES),str(scale),str(first),str(count),'3',str(table),'--portrait']
    encode=['ffmpeg','-y','-v','warning','-nostdin','-xerror','-filter_complex_threads','3',
            '-f','rawvideo','-framerate','24000/1001','-video_size',f'{width}x{active}','-pixel_format','bgra','-i','pipe:0',
            '-framerate','24000/1001','-i',str(matte)]
    if not a.sample: encode+=['-i',str(PROJECT/'Stereo.m4a'),'-i',str(PROJECT/'Surround.m4a'),'-f','ffmetadata','-i',str(ROOT/'render/chapters.ffmeta')]
    encode+=['-filter_complex',vfilter,'-map','[v]']
    if not a.sample: encode+=['-map','2:a','-map','3:a','-c:a','copy','-map_chapters','4','-disposition:a:0','default','-disposition:a:1','0',
        '-metadata:s:a:0','language=eng','-metadata:s:a:1','language=eng','-metadata:s:a:0','handler_name=English Stereo','-metadata:s:a:1','handler_name=English 5.1']
    encode+=codec+['-metadata',f'title=Free Bird · Kingsman in SVG · {a.size} Portrait','-g','72',
            '-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-fps_mode','passthrough',
            '-video_track_timescale','24000','-movflags','+faststart+write_colr','-progress',str(tmp/'progress'),str(tmp/'ready.mp4')]
    with (tmp/'drawing.log').open('w') as d:
        r=sp.Popen(draw,stdout=sp.PIPE,stderr=d)
        try: enc=sp.run(encode,stdin=r.stdout)
        finally: r.stdout.close(); r.wait()
    if r.returncode or enc.returncode: raise RuntimeError('Portrait render failed')
    with (PROJECT/'Checks/integrity.csv').open() as f:
        audit(table,first,count,list(csv.DictReader(f)))
    result=probe(tmp/'ready.mp4')
    stream=result['streams'][0]
    if (stream['width'],stream['height'],int(stream['nb_frames']))!=(width,height,count) or sorted(p['pts'] for p in result['packets'])!=list(range(0,1001*count,1001)):
        raise ValueError(stream)
    if any(stream.get(k)!='bt709' for k in ('color_primaries','color_transfer','color_space')): raise ValueError(str(stream))
    (tmp/'ready.mp4').replace(out)
    print('Finished',out.name,out.stat().st_size,stream)
if __name__=='__main__': main()
