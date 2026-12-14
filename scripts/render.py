#!/usr/bin/env python3
"""Draw the saved SVGs at the requested size. Only the final mux reads audio."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import time

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / 'media/Free Bird - SVG'
FRAMES = PROJECT / 'Frames'
N, LENGTH = 11023, 480
BINARY = ROOT / 'build/render_svg'
def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def probe(file):
    return json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=codec_name,width,height,time_base,color_primaries,color_transfer,color_space,pix_fmt,nb_frames:packet=pts,duration',
        '-of','json',str(file)]))

def verify_video(file,scale,count):
    r=probe(file)
    s=r['streams'][0]
    if (s['codec_name'],s['width'],s['height'],s['time_base'],int(s['nb_frames']))!=('hevc',3840*scale,2160*scale,'1/24000',count):
        raise ValueError(s)
    if any(s.get(key)!='bt709' for key in ('color_space','color_transfer','color_primaries')) or s.get('pix_fmt')!='yuv420p10le':
        raise ValueError(s)
    if sorted(p['pts'] for p in r['packets'])!=list(range(0,count*1001,1001)):
        raise ValueError(f'Invalid frame timing in {file}')
    if any(p.get('duration')!=1001 for p in r['packets']):
        raise ValueError(f'Unexpected packet duration in {file}')

def audit(table,first,count,manifest):
    with table.open() as f:
        data=list(csv.DictReader(f))
    if len(data)!=count:
        raise ValueError(f'Wrong drawing count in {table}')
    for i,row in enumerate(data,first):
        if int(row['frame'])!=i or int(row['paths'])<1 or int(row['contours'])<1 or len(row.get('bgra_sha256',''))!=64:
            raise ValueError(f'Invalid drawing at frame {i}')
        if manifest and any(row[key]!=manifest[i][key] for key in ('sha256','bytes','paths','frame')):
            raise ValueError(f'Drawing {i} differs from the delivered manifest')

def render_chunk(work,scale,start,count,manifest):
    stem=work/f'{start:05d}'
    final=stem.with_suffix('.mp4')
    auditfile=stem.with_suffix('.csv')
    stamp=stem.with_suffix('.complete')
    if stamp.exists() and final.exists() and auditfile.exists():
        audit(auditfile,start,count,manifest)
        with auditfile.open() as check_file:
            for frame in csv.DictReader(check_file):
                if digest(FRAMES/f"{int(frame['frame']):05d}.svg")!=frame['sha256']:
                    raise ValueError('Artwork changed since this chunk was drawn. Choose a new --run name.')
        if stamp.read_text().strip()!=digest(final):
            raise ValueError(f'Checksum failure in {final}')
        verify_video(final,scale,count)
        return final
    if shutil.disk_usage(work).free<18*1024**3:
        raise OSError('Less than 18 GiB available, stopping at a chunk boundary')
    high=scale==4
    w,h,active,y=3840*scale,2160*scale,1608*scale,276*scale
    preset='superfast' if high else 'faster'
    setting='frame-threads=2:pools=9:rc-lookahead=5:bframes=2:ref=2' if high else 'frame-threads=3:pools=8:rc-lookahead=10:bframes=3:ref=2'
    setting+=':colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited:open-gop=0'
    filters=f'scale=out_color_matrix=bt709:out_range=tv:flags=bicubic,format=yuv420p10le,pad={w}:{h}:0:{y},setsar=1'
    temp=stem.with_suffix('.partial.mp4')
    draw=[str(BINARY),str(FRAMES),str(scale),str(start),str(count),'3' if high else '4',str(auditfile)]
    encode=['ffmpeg','-nostdin','-v','info','-nostats','-xerror','-y','-filter_threads','4',
            '-f','rawvideo','-video_size',f'{w}x{active}','-pixel_format','bgra','-framerate','24000/1001','-i','pipe:0',
            '-an','-vf',filters,'-c:v','libx265','-preset',preset,'-crf','14','-x265-params',setting,
            '-tag:v','hvc1','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',
            '-g','72','-fps_mode','passthrough','-video_track_timescale','24000','-movflags','+write_colr',
            '-stats_period','5','-progress',str(stem.with_suffix('.progress')),str(temp)]
    print(time.strftime('%H:%M:%S'), 'Drawing',start,'through',start+count-1,flush=True)
    with stem.with_suffix('.draw').open('w') as dlog, stem.with_suffix('.encode').open('w') as elog:
        drawer=sp.Popen(draw,stdout=sp.PIPE,stderr=dlog)
        try:
            result=sp.run(encode,stdin=drawer.stdout,stderr=elog)
        finally:
            drawer.stdout.close()
            drawer.wait()
    if result.returncode or drawer.returncode:
        raise RuntimeError('See '+str(stem)+' .draw and .encode for details')
    audit(auditfile,start,count,manifest)
    verify_video(temp,scale,count)
    temp.replace(final)
    stamp.write_text(digest(final)+'\n')
    return final

def mux(work,scale,items,out):
    listing=work/'segments.ffconcat'
    text='ffconcat version 1.0\n'
    for movie,n in items:
        text+=f'file {movie.name}\nduration {n*1001/24000:.9f}\n'
    listing.write_text(text)
    out.parent.mkdir(exist_ok=True,parents=True)
    if out.exists():
        raise FileExistsError(out)
    temp=out.with_suffix('.partial.mp4')
    args=['ffmpeg','-v','warning','-nostdin','-xerror','-y','-f','concat','-safe','1','-i',str(listing),
        '-i',str(PROJECT/'Surround.m4a'),'-i',str(PROJECT/'Stereo.m4a'),'-f','ffmetadata','-i',str(ROOT/'render/chapters.ffmeta'),
        '-map','0:v:0','-map','1:a:0','-map','2:a:0','-map_chapters','3','-c','copy','-tag:v','hvc1',
        '-metadata',f'title=Kingsman · Free Bird — SVG Rotoscope {scale*4}K',
        '-metadata','comment=11,023 individual SVG drawings. Original 5.1 and stereo sound.',
        '-metadata:s:a:0','language=eng','-metadata:s:a:1','language=eng',
        '-metadata:s:a:0','handler_name=English 5.1','-metadata:s:a:1','handler_name=English Stereo',
        '-disposition:a:0','default','-disposition:a:1','0','-video_track_timescale','24000','-movflags','+faststart+write_colr',str(temp)]
    sp.run(args,check=True)
    verify_video(temp,scale,sum(n for _,n in items))
    temp.rename(out)
    print('Complete',out.name,out.stat().st_size,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size',choices=['8K','16K'])
    parser.add_argument('--run',default='release',help='Independent cache name for a new drawing set')
    parser.add_argument('--edited',action='store_true',help='Allow modified geometry within the supported SVG subset. Use a fresh run name.')
    parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    if not a.run.replace('-','').replace('_','').isalnum() or (a.edited and a.run=='release'):
        parser.error('Choose a simple new --run name for edited drawings')
    scale={'8K':2,'16K':4}[a.size]
    work=ROOT/'work'/a.run/a.size
    out=a.output or ROOT/'media/Movies'/f'Kingsman - Free Bird - Rotoscope {a.size}.mp4'
    if out.exists(): raise FileExistsError(out)
    work.mkdir(exist_ok=True,parents=True)
    with (PROJECT/'Checks/integrity.csv').open() as f:
        manifest=list(csv.DictReader(f)) if not a.edited else []
    if not a.edited and len(manifest)!=N: raise ValueError('Incomplete frame index')
    if not BINARY.exists(): sp.run(['bash',str(ROOT/'render/build.sh')],check=True)
    items=[]
    for start in range(0,N,LENGTH):
        n=min(LENGTH,N-start)
        items.append((render_chunk(work,scale,start,n,manifest),n))
    mux(work,scale,items,out)

if __name__=='__main__': main()
