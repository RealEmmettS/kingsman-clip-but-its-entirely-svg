#!/usr/bin/env python3
"""Join independent path-reader reports, checksums, quality data and frame comparison measurements."""
import bisect, collections, csv, hashlib, json, math, re, statistics, sys
from pathlib import Path
from render import ROOT, N, PROJECT, FRAMES

def table(file):
    with file.open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    if [int(r['frame']) for r in rows]!=list(range(N)): raise ValueError(f'Incomplete: {file}')
    return rows

def main(directory):
    data=PROJECT/'Checks'
    manifest=table(data/'integrity.csv')
    geometry=table(data/'closed-paths.csv')
    qa=table(data/'quality.csv')
    edge=table(data/'edge-checks.csv')
    drawing=table(directory/'drawings.csv')
    scores=[dict(p.split(':',1) for p in row.split()) for row in (directory/'psnr.txt').read_text().splitlines()]
    if [int(r['n']) for r in scores]!=list(range(1,N+1)): raise ValueError('Invalid PSNR table')
    report=directory/'results'
    report.mkdir(parents=True,exist_ok=True)
    totals=collections.Counter()
    group=('tone','tint','refine','restore','fine')
    titles=('Kentucky','Free Bird','Aftermath','Outside the Church')
    chapter_starts=(0,2550,7765,8766)
    with (report/'frame-index.csv').open('w',newline='') as csvfile:
        out=csv.writer(csvfile,lineterminator='\n')
        out.writerow(['file','pts_24000','time_seconds','chapter','paths',*group,'contours','lines','quadratic_curves','correction_passes','luma_mae_before','luma_mae_after','source_edges','matched_edges','svg_vs_4k_psnr_db','bytes','sha256'])
        for i,(m,g,q,e,d,s) in enumerate(zip(manifest,geometry,qa,edge,drawing,scores)):
            file=FRAMES/f'{i:05d}.svg'
            art=file.read_bytes()
            ids=re.findall(rb'<path id="([a-z0-9-]+)"',art)
            layers=collections.Counter(x.decode().split('-')[0] for x in ids)
            if (len(ids)!=len(set(ids)) or set(layers)-set(group) or len(ids)!=int(m['paths']) or
                m['sha256']!=hashlib.sha256(art).hexdigest() or len(art)!=int(m['bytes']) or
                any(m[k]!=d[k] for k in ['paths','bytes','sha256']) or int(m['presentation_time_24000'])!=i*1001 or
                g['contours']!=d['contours'] or int(g['endpoints_not_coincident'])!=0 or
                int(d['line_segments'])+int(d['quadratic_curves'])!=int(g['segments']) or
                q['bytes']!=m['bytes'] or q['nodes']!=g['knots']):
                raise ValueError(f'Inconsistent drawing at {file.name}')
            chapter=titles[bisect.bisect_right(chapter_starts,i)-1]
            out.writerow([file.name,i*1001,f'{i*1001/24000:.9f}',chapter,len(ids),
                          *(layers[k] for k in group),d['contours'],d['line_segments'],d['quadratic_curves'],q['passes'],
                          q['before_mae'],q['after_mae'],e['source_edges'],e['matching_edges'],s['psnr_avg'],len(art),m['sha256']])
            totals.update(layers)
            for k in ['paths','bytes','contours','line_segments','quadratic_curves']: totals[k]+=int(d[k])
            if i%1000==0: print(file.name,flush=True)
    psnr=[float(s['psnr_avg']) for s in scores]
    pooled=re.search(r'PSNR .*?average:([0-9.]+)',(directory/'ffmpeg.log').read_text())
    if pooled is None: raise ValueError('Missing whole-film PSNR measurement')
    def strong(start,stop):
        src=sum(int(r['source_edges']) for r in edge[start:stop])
        dst=sum(int(r['matching_edges']) for r in edge[start:stop])
        return {'matched':dst,'total':src,'percent':round(100*dst/src,4)}
    results={
        'frames':N,'first':0,'last':N-1,'time_base':'1/24000','ticks_per_frame':1001,
        'duration_seconds':N*1001/24000,'geometry':dict(totals),'unclosed_contours':0,
        'correction_passes':dict(collections.Counter(q['passes'] for q in qa)),
        'mean_absolute_luma_error':{k:statistics.mean(float(r[k+'_mae']) for r in qa) for k in ('before','after')},
        'reference_edge_match_4k':{'all':strong(0,N),'doorway':strong(9004,9118),'09100':strong(9100,9101)},
        'independent_svg_redraw_vs_encoded_4k':{
            'frames':len(scores),'pooled_psnr_db':float(pooled.group(1)),'avg_frame_psnr_db':round(statistics.mean(psnr),5),
            'min_frame_psnr_db':min(psnr),'min_frame':psnr.index(min(psnr)),
            'max_frame_psnr_db':max(psnr),'max_frame':psnr.index(max(psnr)),
            'method':'FFmpeg PSNR on BT.709 YUV420P at 3840 x 2160 with letterboxing. Pooled error and arithmetic mean of individual frame scores are reported separately.'}}
    text=json.dumps(results,indent=2,allow_nan=False)
    (report/'proof.json').write_text(text+'\n')
    print(text)
if __name__=='__main__': main(Path(sys.argv[1]))
