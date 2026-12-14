"""Optional whole-movie checks against the supplied HDR reference at two scales."""
import csv
import json
import os
from pathlib import Path
import statistics
import subprocess as sp
import sys
import tempfile
from render import ROOT,N,digest

REPORT=ROOT/'checks/camera'
REFERENCE=Path(os.environ.get('REFERENCE',ROOT/'media/Source/Kingsman - The Secret Service - Free Bird Church Scene (4K HDR).mp4')).resolve()

def grid(crop,fmt):
    return ['-map','0:v:0','-an','-vf',crop+',scale=1536:644:flags=area,format='+fmt+',extractplanes=y',
            '-threads','2','-fps_mode','passthrough','-f','rawvideo','pipe:1']

def summarize(rows):
    candidates=sum(int(r['source_edges']) for r in rows)
    matched=sum(int(r['matching_edges']) for r in rows)
    correlation=[float(r['luma_correlation']) for r in rows]
    excess=[float(r['extra_bright_fraction']) for r in rows]
    return {
        'frames':len(rows),'matched_edges':matched,'source_edges':candidates,
        'matched_percent':round(100*matched/candidates,5),
        'mean_luma_correlation':round(statistics.mean(correlation),7),
        'min_luma_correlation':min(correlation),'min_correlation_frame':int(rows[correlation.index(min(correlation))]['frame']),
        'mean_luma_difference':round(statistics.mean(float(r['mean_absolute_luma_difference']) for r in rows),6),
        'mean_extra_bright_fraction':round(statistics.mean(excess),9),
        'max_extra_bright_fraction':max(excess),'max_extra_bright_frame':int(rows[excess.index(max(excess))]['frame']),
    }

def measure(movie,key,scratch):
    with (scratch/'edge-checks.csv').open() as f: edges=list(csv.DictReader(f))
    with (scratch/'render-checks.csv').open() as f: brightness=list(csv.DictReader(f))
    if len(edges)!=N or len(brightness)!=N: raise ValueError('Incomplete camera review')
    rows=[]
    for i,(e,b) in enumerate(zip(edges,brightness)):
        if int(e['frame'])!=i or int(b['frame'])!=i: raise ValueError('Picture order')
        rows.append({**e,**b})
    # The camera motion checks use the same thresholds as the original 4K review.
    jumps=[]
    repeats=[]
    for i,r in enumerate(rows):
        x,y=float(r['source_frame_change']),float(r['render_frame_change'])
        if (x>17 and y<8) or (x<8 and y>17): jumps.append(i)
        if x>1 and y<.01: repeats.append(i)
    result={'file':movie.relative_to(ROOT).as_posix(),'movie_sha256':digest(movie),
            'reference_sha256':(ROOT/'checks/reference.sha256').read_text().strip(),
            'method':'1536 x 644 oriented gradient checks. 384 x 160 luma, motion and highlights against the tone-mapped reference. Active picture only.',
            'overall':summarize(rows),'doorway':summarize(rows[9004:9118]),'09100':summarize(rows[9100:9101]),
            'unexpected_repeats':repeats,'unexpected_cuts':jumps}
    REPORT.mkdir(exist_ok=True,parents=True)
    with (REPORT/(key+'.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    (REPORT/(key+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print('Camera',key,result['overall']['matched_percent'],'percent of strong edges matched. Doorway',result['doorway']['matched_percent'],flush=True)
    if jumps or repeats:
        raise ValueError(f'Inspect unexpected cuts {jumps} and repeats {repeats}')

def decode_pair(cmd,movie,key,output,crop,hardware):
    if digest(REFERENCE)!=(ROOT/'checks/reference.sha256').read_text().strip():
        raise ValueError('Unexpected assembled reference. Check REFERENCE.')
    program=ROOT/'build/edges'
    if not program.exists():
        sp.run(['bash',str(ROOT/'render/build.sh')],check=True)
    with tempfile.TemporaryDirectory(prefix='review-'+key+'-',dir=output.parent) as folder:
        scratch=Path(folder)
        source=['ffmpeg','-nostdin','-loglevel','error','-xerror','-y','-threads','3','-filter_threads','2']
        if hardware: source+=['-hwaccel','videotoolbox']
        master='crop=3840:1608:0:276'
        source+=['-i',str(REFERENCE),'-map','0:v:0','-an','-vf',master+',scale=384:160:flags=area,format=yuv420p10le,extractplanes=y',
                 '-threads','2','-fps_mode','passthrough','-f','rawvideo',str(scratch/'sourceQA.luma')]
        # Both decoders stream aligned luma planes directly into the gradient reader.
        # Keeping the large grids in pipes avoids over 30 GB of additional disk per film.
        with sp.Popen(source+grid(master,'yuv420p10le'),stdout=sp.PIPE) as a, \
             sp.Popen(cmd+grid(crop,'yuv420p'),stdout=sp.PIPE) as b, \
             (scratch/'edge-checks.csv').open('w') as f:
            fds=(a.stdout.fileno(),b.stdout.fileno())
            try:
                sp.run([str(program),*(f'/dev/fd/{n}' for n in fds),str(N)],stdout=f,pass_fds=fds,check=True)
            finally:
                a.stdout.close()
                b.stdout.close()
            if a.wait() or b.wait(): raise RuntimeError('Decoder error during camera comparison')
        for path in [scratch/'sourceQA.luma',output]:
            if path.stat().st_size!=N*384*160*2: raise ValueError(f'Frame count for {path}')
        (scratch/'movieQA.luma').symlink_to(output.resolve())
        sp.run([sys.executable,str(ROOT/'render/review/metrics.py')],cwd=scratch,check=True)
        measure(movie,key,scratch)
