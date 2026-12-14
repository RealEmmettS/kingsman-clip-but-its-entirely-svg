#!/usr/bin/env python3
"""Check every timestamp, original AAC stream, chapter, decoded frame and image change in an export."""
import argparse, csv, json, os, re, subprocess as sp
from fractions import Fraction
from pathlib import Path
import numpy as np
from render import ROOT, N, digest
from package import GROUPS
from sound import verify as verify_sound

TMP=ROOT/'work/movie-checks'
REPORT=ROOT/'checks/movies'
SHA={6:'52e7dff6fe32c76dc4857a60f4521623fbd4defaaccafb344fbbc7fb57526304',
     2:'0375dc71d32576323f509aef209e3d379fe17aa3d84f3fa89af535981712ddee'}
TIMES=[0,2550,7765,8766,N]
CHAPTERS=['Kentucky','Free Bird','Aftermath','Outside the Church']
PROFILES={'4k':(3840,2160,1608),'8k':(7680,4320,3216),'16k':(15360,8640,6432),
          '4k-portrait':(2160,3840,904),'8k-portrait':(4320,7680,1808),'preview':(1920,804,804)}
for k in ('4k','8k'): PROFILES['web-'+k]=PROFILES[k]

def check(ok,why):
    if not ok: raise ValueError(why)

def inventory(file,key):
    w,h,active=PROFILES[key]
    d=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_chapters','-of','json',str(file)]))
    streams=d['streams']
    video=[s for s in streams if s['codec_type']=='video']
    audio=[s for s in streams if s['codec_type']=='audio']
    check(len(video)==1,'Expected one video stream')
    v=video[0]
    expected='h264' if '4k' in key or key=='preview' else 'hevc'
    check((v['codec_name'],v['width'],v['height'],int(v['nb_frames']))==(expected,w,h,N),v)
    check(v['codec_tag_string']==('avc1' if expected=='h264' else 'hvc1'),'MP4 video tag')
    check(v['pix_fmt']==('yuv420p' if expected=='h264' else 'yuv420p10le'),v['pix_fmt'])
    check(all(v.get(k)=='bt709' for k in ('color_primaries','color_space','color_transfer')) and v['color_range']=='tv','Color tags')
    check(v['time_base']=='1/24000' and v['avg_frame_rate']=='24000/1001' and int(v['duration_ts'])==1001*N,'Video time base')
    packets=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts,duration','-of','json',str(file)]))['packets']
    check(sorted(p['pts'] for p in packets)==list(range(0,N*1001,1001)) and all(p['duration']==1001 for p in packets),'Frame timestamps')
    if key!='preview':
        check(len(d['chapters'])==len(CHAPTERS),'Chapter count')
        for i,c in enumerate(d['chapters']):
            t=Fraction(c['time_base'])
            check(c['tags']['title']==CHAPTERS[i] and t*int(c['start'])==Fraction(TIMES[i]*1001,24000)
                  and t*int(c['end'])==Fraction(TIMES[i+1]*1001,24000),'Chapter timing')
    channels=[s['channels'] for s in audio]
    check(sorted(channels)==([2] if key=='preview' else [2,6]),channels)
    check(channels==([2] if key=='preview' else [6,2] if key in ('4k','8k','16k') else [2,6]),'Track order')
    check([s['disposition']['default'] for s in audio]==[1]+[0]*(len(audio)-1),'Audio defaults')
    timed=verify_sound(file,channels)
    text=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(file),'-map','0:a','-c:a','copy','-f','streamhash','-hash','sha256','-'],text=True)
    sums=[line.split(',')[-1].strip().split('=')[-1].lower() for line in text.splitlines() if line and line[0].isdigit()]
    check(sums==[SHA[n] for n in channels],sums)
    for s in audio:
        check(s['codec_name']=='aac' and int(s['start_pts'])==0,s['codec_name'])
        check(abs(float(s['duration'])-N*1001/24000)<0.025,'Audio duration')
    return {'file':str(file.relative_to(ROOT)), 'bytes':file.stat().st_size,'sha256':digest(file),
            'video':{k:v[k] for k in ('width','height','codec_name','codec_tag_string','profile','pix_fmt','avg_frame_rate','time_base','color_primaries','color_space','color_transfer','color_range')},
            'frame_count':len(packets),'step_ticks':1001,'duration_ticks':1001*N,'duration_seconds':N*1001/24000,
            'active_height':active,'chapters':[c['tags']['title'] for c in d.get('chapters',[])],
            'timed_packets_sha256':{k:v['timed_packets_sha256'] for k,v in timed.items()},
            'audio':[{'channels':s['channels'],'rate':int(s['sample_rate']),'sha256':a,'packets':int(s['nb_frames']),'default':bool(s['disposition']['default'])} for s,a in zip(audio,sums)]}

def decode(file,key,out,hardware,camera=False):
    w,h,active=PROFILES[key]
    base=['ffmpeg','-loglevel','error','-nostdin','-y','-xerror','-threads','4','-filter_threads','3']
    if hardware and key!='16k': base+=['-hwaccel','videotoolbox']
    crop=f'crop={w}:{active}:0:{(h-active)//2}'
    filt=crop+',scale=384:160:flags=area,format=yuv420p10le,extractplanes=y'
    cmd=base+['-i',str(file),'-map','0:v:0','-an','-vf',filt,'-fps_mode','passthrough','-progress',str(out.with_suffix('.progress')),
              '-threads','2','-f','rawvideo',str(out),'-map','0:a','-vn','-f','null',os.devnull]
    print('Decoding',key,flush=True)
    if camera:
        from camera import decode_pair
        decode_pair(cmd,file,key,out,crop,hardware)
    else:
        sp.run(cmd,check=True)
    check(out.stat().st_size==384*160*2*N,'Wrong number of decoded frames')

def compare(current,reference,table):
    # Compare corresponding luma samples in the active picture. Exclude both kinds of matte.
    ref=np.memmap(reference,np.uint16,'r',shape=(N,160*384))
    movie=np.memmap(current,np.uint16,'r',shape=(N,160*384))
    scores=[]
    with table.open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['frame','luma_mae','p99_absolute_error','correlation','reference_motion','movie_motion','extra_bright_fraction'])
        for start in range(0,N,24):
            a=(ref[start:start+24].astype('float32')-64)*(255/876)
            b=(movie[start:start+24].astype('float32')-64)*(255/876)
            if not start: pa,pb=a[0],b[0]
            distance=np.abs(a-b)
            mae=distance.mean(axis=1)
            p99=np.partition(distance,int(.99*distance.shape[1]),axis=1)[:,int(.99*distance.shape[1])]
            x=a-a.mean(axis=1,keepdims=True);y=b-b.mean(axis=1,keepdims=True)
            corr=(x*y).mean(axis=1)/np.maximum(1e-8,np.sqrt((x*x).mean(axis=1)*(y*y).mean(axis=1)))
            motionA=np.abs(np.diff(a,axis=0,prepend=pa[None])).mean(axis=1)
            motionB=np.abs(np.diff(b,axis=0,prepend=pb[None])).mean(axis=1)
            pa,pb=a[-1],b[-1]
            bright=((a<208)&(b>=235)).mean(1)
            for i,row in enumerate(zip(mae,p99,corr,motionA,motionB,bright),start):
                scores.append(row)
                writer.writerow([i,*[f'{v:.7f}' for v in row]])
    matrix=np.array(scores)
    mae,p99,corr,mref,mmovie,bright=matrix.T
    summary={'frames':len(scores),'method':'384 x 160 active picture, luma values on 0 to 255 scale against released 4K',
             'mean_absolute_error':float(mae.mean()),'max_frame_mean_absolute_error':float(mae.max()),
             'worst_frame_by_mean_absolute_error':int(mae.argmax()),'min_correlation':float(corr.min()),
             'worst_frame_by_correlation':int(corr.argmin()),'mean_correlation':float(corr.mean()),
             'max_extra_bright_fraction':float(bright.max()),'max_motion_difference':float(abs(mref-mmovie).max()),
             'unexpected_repeats':np.where((mref>1)&(mmovie<.01))[0].tolist(),
             'unexpected_cuts':np.where(((mref>17)&(mmovie<8))|((mref<8)&(mmovie>17)))[0].tolist()}
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('items',nargs='+',choices=sorted(PROFILES))
    p.add_argument('--hardware',action='store_true',help='Use VideoToolbox except on the 16K file')
    p.add_argument('--camera',action='store_true',help='Compare every decoded picture with the supplied HDR reference')
    a=p.parse_args()
    TMP.mkdir(parents=True,exist_ok=True); REPORT.mkdir(parents=True,exist_ok=True)
    ref=TMP/'4k.luma'
    stamp=TMP/'4k.sha256'
    for key in a.items:
        file=GROUPS[key][0]
        result=inventory(file,key)
        out=TMP/(key+'.luma')
        decode(file,key,out,a.hardware,a.camera)
        result['decoded_frames']=out.stat().st_size//(384*160*2)
        result['audio_decoded']=True
        if key=='4k':
            stamp.write_text(result['sha256']+' '+digest(ref)+'\n')
        else:
            master=GROUPS['4k'][0]
            master_hash=digest(master)
            if not ref.is_file() or not stamp.is_file() or stamp.read_text().split()!=[master_hash,digest(ref)]:
                decode(master,'4k',ref,a.hardware)
                stamp.write_text(master_hash+' '+digest(ref)+'\n')
            result['compare']=compare(out,ref,REPORT/(key+'.csv'))
            result['compare']['master_sha256']=master_hash
            out.unlink()
        (REPORT/(key+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        print('Verified',key,result.get('compare',result['sha256']),flush=True)
        if key!='4k':
            summary=result['compare']
            check(not summary['unexpected_repeats'] and not summary['unexpected_cuts'],'Review motion anomalies')
if __name__=='__main__':main()
