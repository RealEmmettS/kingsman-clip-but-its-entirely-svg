#!/usr/bin/env python3
"""Compare the active area of each complete web landscape to its full-size master in native YUV."""
import argparse,csv,json,math,re,statistics
from pathlib import Path
import subprocess as sp
from package import ROOT,GROUPS
from render import N,digest

def pairs(file):
    return [dict(re.findall(r'([\w]+):\s*(\S+)',row)) for row in file.read_text().splitlines()]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('size',choices=['4k','8k'])
    p.add_argument('--hardware',action='store_true')
    a=p.parse_args()
    scale=1 if a.size=='4k' else 2
    scratch=ROOT/'work/web-compare'/a.size
    destination=ROOT/'checks/web'
    scratch.mkdir(exist_ok=True,parents=True)
    destination.mkdir(exist_ok=True,parents=True)
    original=GROUPS[a.size][0]
    variant=GROUPS['web-'+a.size][0]
    metadata=[]
    for key in [a.size,'web-'+a.size]:
        report=json.loads((ROOT/f'checks/movies/{key}.json').read_text())
        if report['sha256']!=digest(GROUPS[key][0]) or report['decoded_frames']!=N:
            raise ValueError('Reverify '+key+' before comparison')
        metadata.append(report['sha256'])
    w,h=3840*scale,1608*scale
    fmt='yuv420p' if scale==1 else 'yuv420p10le'
    crop=f'crop={w}:{h}:0:{276*scale},format={fmt},split=2'
    cmd=['ffmpeg','-hide_banner','-v','info','-nostats','-xerror','-nostdin','-filter_complex_threads','3','-y']
    for movie in [original,variant]:
        cmd+=['-threads','3']
        if a.hardware: cmd+=['-hwaccel','videotoolbox']
        cmd+=['-i',str(movie)]
    filters=(f'[0:v]{crop}[ma][mb];[1:v]{crop}[wa][wb];'
             '[wa][ma]psnr=stats_file=psnr.txt:shortest=1:repeatlast=0[p];'
             '[wb][mb]ssim=stats_file=ssim.txt:shortest=1:repeatlast=0[s]')
    cmd+=['-filter_complex',filters,'-map','[p]','-map','[s]','-an','-fps_mode','passthrough',
          '-progress','progress','-stats_period','5','-f','null','-']
    with (scratch/'compare.log').open('w') as err:
        sp.run(cmd,cwd=scratch,stderr=err,check=True)
    psnr,ssim=pairs(scratch/'psnr.txt'),pairs(scratch/'ssim.txt')
    if len(psnr)!=N or len(ssim)!=N: raise ValueError('Incomplete recording')
    scores=[]
    for i,(p,s) in enumerate(zip(psnr,ssim)):
        if int(p['n'])!=i+1 or int(s['n'])!=i+1: raise ValueError('Frame order')
        scores.append([i,*[float(p['psnr_'+k]) for k in ('avg','y','u','v')],*[float(s[k]) for k in ('All','Y','U','V')]])
    with (destination/(a.size+'.csv')).open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['frame','psnr_db','psnr_y','psnr_u','psnr_v','ssim','ssim_y','ssim_u','ssim_v'])
        writer.writerows(scores)
    log=(scratch/'compare.log').read_text()
    pooled=re.search(r'PSNR .*?average:([0-9.]+)',log)
    if pooled is None: raise ValueError('Missing pooled score')
    per_frame=[r[1] for r in scores]
    similarity=[r[5] for r in scores]
    info={'edition':a.size,'master_sha256':metadata[0],'web_sha256':metadata[1],
          'frames':len(scores),'active_width':w,'active_height':h,'pixel_format':fmt,
          'method':'PSNR and SSIM between the two aligned MP4s at native resolution, excluding letterboxing.',
          'pooled_psnr_db':float(pooled.group(1)),'lowest_frame_psnr_db':min(per_frame),
          'lowest_psnr_frame':per_frame.index(min(per_frame)),
          'mean_ssim':round(statistics.mean(similarity),7),'min_ssim':min(similarity),
          'lowest_ssim_frame':similarity.index(min(similarity))}
    (destination/(a.size+'.json')).write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
    print(json.dumps(info,indent=2))
if __name__=='__main__':main()
