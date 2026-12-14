#!/usr/bin/env python3
"""Collate the checked movies and release assets into readable, deterministic release tables."""
import csv,hashlib,json
from pathlib import Path
from package import ROOT,GROUPS,TAG
from render import N,digest
from surfaces import check as check_surfaces
from check_rebuild import check as check_rebuild
from detail_16k import check as check_detail

CHECK=ROOT/'checks'
def read(directory,name):
    return json.loads((CHECK/directory/(name+'.json')).read_text())

PROFILES={'4k':'4K master','8k':'8K master','16k':'16K master','web-4k':'4K landscape',
          'web-8k':'8K landscape','4k-portrait':'4K portrait','8k-portrait':'8K portrait','preview':'HD preview'}

def check_sections(record, table, surfaces, film_sha):
    """Check the sparse 8K audit against the complete raw drawings and final MP4."""
    if (record['web_sha256']!=film_sha or record['frames']!=N
            or record['matching_muxed_packets']!=N or digest(table)!=record['redraw_csv_sha256']):
        raise ValueError('Stale 8K replacement record')
    lines=table.read_bytes().splitlines(keepends=True)
    with table.open(newline='') as f:
        draws=list(csv.DictReader(f))
    if len(lines)!=len(draws)+1 or not draws:
        raise ValueError('Invalid sparse audit')
    pos=cursor=0
    for group in record['replacements']:
        start,end=group['start'],group['end']
        if not cursor<=start<end<=N or start%72 or end%72:
            raise ValueError(f'Invalid 8K replacement interval at {start}')
        stop=pos+end-start
        section=lines[0]+b''.join(lines[pos+1:stop+1])
        if stop>len(draws) or hashlib.sha256(section).hexdigest()!=group['drawing_sha256']:
            raise ValueError(f'Invalid 8K drawing table at {start}')
        for i,row in enumerate(draws[pos:stop],start):
            if (int(row['frame'])!=i or row['sha256']!=surfaces[i]['svg_sha256']
                    or row['bgra_sha256']!=surfaces[i]['8k_bgra_sha256']):
                raise ValueError(f'8K redraw differs at {i:05d}')
        pos,cursor=stop,end
    if (len(draws)!=pos or record['redrawn_frames_matching_initial_surfaces']!=pos
            or record['untouched_video_packets']!=N-pos):
        raise ValueError('Unexpected 8K replacement count')
    return pos

def compare_initial_web_encode(sections):
    """Relate the first and final 8K measurements to the same decoded master."""
    initial, final = (read('web', key) for key in ('8k-first','8k'))
    if (initial['master_sha256'] != final['master_sha256']
            or initial['web_sha256'] != sections['first_encode_sha256']
            or final['web_sha256'] != sections['web_sha256']):
        raise ValueError('Wrong 8K comparison')
    changed = {i for r in sections['replacements'] for i in range(r['start'],r['end'])}
    scores = []
    for name,summary in [('8k-first',initial),('8k',final)]:
        with (CHECK/'web'/(name+'.csv')).open(newline='') as data:
            rows = list(csv.DictReader(data))
        if [int(r['frame']) for r in rows] != list(range(N)):
            raise ValueError('Incomplete 8K scores')
        values = [float(r['ssim']) for r in rows]
        if (min(values) != summary['min_ssim'] or min(values) < 0 or max(values) > 1
                or abs(sum(values)/N - summary['mean_ssim']) > 1e-6):
            raise ValueError('Wrong 8K summary')
        scores.append(values)
    before, after = scores
    if any(a != b and i not in changed for i,(a,b) in enumerate(zip(before,after))):
        raise ValueError('Unexpected picture change outside the revised passages')
    up = sum(b > a for a,b in zip(before,after))
    down = sum(b < a for a,b in zip(before,after))
    return (f'Compared with the [first 8K encode](web/8k-first.json), {up:,} frames had higher SSIM, '
            f'{N-up-down:,} were unchanged at the recorded precision and {down:,} scored lower. '
            f'The minimum moved from {min(before):.6f} to {min(after):.6f}. '
            f'The number of pictures below 0.98 moved from {sum(x<0.98 for x in before):,} to '
            f'{sum(x<0.98 for x in after):,}. Both [initial](web/8k-first.csv) and [final](web/8k.csv) '
            'scores use the same higher-bitrate master. This measures compression fidelity. '
            'The [crop from frame 04617](../media/Comparisons/8K%20-%20Compression%20review%2004617.png) '
            'shows the first web encode on the left and the selected one on the right.')


def main():
    proof=json.loads((CHECK/'proof.json').read_text())
    if proof['frames']!=N: raise ValueError('Missing vector evidence')
    painted=check_surfaces()
    rebuilt=check_rebuild(painted)
    chrome=read('rebuild','chrome')
    door=json.loads((CHECK/'doorway.json').read_text())
    if set(door['decoded'])!=set(PROFILES) or door['frame']!=9100 or door['svg_sha256']!=painted[9100]['svg_sha256']:
        raise ValueError('Incomplete doorway evidence')
    for key in ['4k','8k','16k']:
        if door['uncompressed'][key]['bgra_sha256']!=painted[9100][key+'_bgra_sha256']:
            raise ValueError('Doorway test surface differs at '+key)
    surfaces=json.loads((CHECK/'surfaces.json').read_text())
    sound=json.loads((CHECK/'sound.json').read_text())
    if sound['reference_sha256']!=(CHECK/'reference.sha256').read_text().strip():
        raise ValueError('Missing sound reference')
    master=read('movies','4k')
    names=set(GROUPS)|{'frames'}
    actual={p.stem for p in (CHECK/'release').glob('*.json')}
    if actual!=names: raise ValueError('Check release manifests '+str(actual^names))
    assets={}
    films={}
    for group in sorted(names):
        d=read('release',group)
        if d['release']!=TAG: raise ValueError(group)
        for a in d['assets']:
            if a['name'] in assets: raise ValueError('Duplicate '+a['name'])
            assets[a['name']]=a
        if group=='frames':
            if d['count']!=N: raise ValueError(group)
            continue
        if group in ('proof','silent'):
            path = GROUPS[group][0]
            if ROOT/d['file'] != path or d['sha256'] != digest(path) or d['bytes'] != path.stat().st_size:
                raise ValueError('Stale evidence file '+group)
            if group=='silent' and d['sha256']!=rebuilt['silent_rebuild_mp4_sha256']:
                raise ValueError('Different silent render')
        if group in PROFILES:
            result=read('movies',group)
            source=read('camera',group)
            for key in ['sha256','file','bytes']:
                if result[key]!=d[key]: raise ValueError((group,key))
            if result['decoded_frames']!=N or result['frame_count']!=N or not result['audio_decoded']:
                raise ValueError('Incomplete decode '+group)
            if source['movie_sha256']!=result['sha256'] or (group!='4k' and result['compare']['master_sha256']!=master['sha256']):
                raise ValueError('Stale reference comparison '+group)
            keys=['2'] if group=='preview' else ['2','6']
            if result['timed_packets_sha256']!={k:sound['tracks'][k]['timed_packets_sha256'] for k in keys}:
                raise ValueError('Check audio timestamps and payloads '+group)
            if (source['overall']['frames'],source['doorway']['frames'])!=(N,114):
                raise ValueError('Incomplete reference review '+group)
            if (source['file']!=result['file'] or source['reference_sha256']!=(CHECK/'reference.sha256').read_text().strip()):
                raise ValueError('Different input film '+group)
            for comparison in [source,result.get('compare')]:
                if comparison and (comparison['unexpected_cuts'] or comparison['unexpected_repeats']):
                    raise ValueError('Motion gap '+group)
            with (CHECK/'camera'/(group+'.csv')).open() as f:
                if [int(row['frame']) for row in csv.DictReader(f)]!=list(range(N)): raise ValueError(group)
            films[group]=(result,source)
    sections=read('web','8k-sections')
    replaced=check_sections(sections, CHECK/'web/8k-detail.csv', painted, films['web-8k'][0]['sha256'])
    detail, measurement=check_detail(painted, films['16k'][0]['sha256'])
    for sample in ('02780','09100'):
        frame=ROOT/'media/Free Bird - SVG/Frames'/(sample+'.svg')
        copy=ROOT/('docs/assets' if sample=='02780' else 'media/Comparisons')/(sample+'.svg')
        if digest(frame)!=digest(copy): raise ValueError(sample)
    (CHECK/'release/SHA256SUMS').write_text(''.join(f"{assets[name]['sha256']}  {name}\n" for name in sorted(assets)))
    lines=[
        '# Verification record',
        '',
        'Every picture was decoded in all eight playable editions. For the 16K edit, measurements from unchanged, byte-identical pictures were retained. The edited passages and their boundaries were decoded again. Each edition has **11,023 video frames**. The first sample is at zero and each new frame advances 1,001 ticks on a 24,000-tick clock. The active picture excludes black letterboxing and the portrait background.',
        '',
        '## Could there be a video underneath the drawings?',
        '',
        'The [independent XML audit](rebuild/xml.json) accepted only a root SVG, a title, a solid rectangle and filled paths. The drawing contents were distinct at every frame, even after excluding their titles. The [layer demonstration](../docs/proof/09100-layers.svg) uses the unchanged geometry from 09100.svg.',
        '',
        f'A [separate silent render](rebuild/README.md) used just the saved drawings. Its processes could not read movie files. All **{rebuilt["byte_identical_pictures"]:,} H.264 pictures** and their timing matched the 4K master byte for byte. The comparison covered {rebuilt["release_video_bytes"]:,} compressed picture bytes. See the [results](rebuild/result.json) and [per-picture hashes](rebuild/packets.csv). The original sound remains in the released movies.',
        '',
        '## Exports',
        '',
        'The file column links to the codec, duration, frame count, complete SHA-256 and packet hashes. The reference column opens the matching camera comparison. The final column opens the per-frame table.',
        '',
        '| File | Canvas | Video | Audio | Bytes | Reference edges | Doorway | Frame table |',
        '| --- | ---: | --- | --- | ---: | ---: | ---: | --- |'
    ]
    for group,label in PROFILES.items():
        r,c=films[group]
        video=r['video']
        codec={'hevc':'HEVC 10-bit','h264':'H.264'}[video['codec_name']]
        audio=' + '.join(['5.1' if a['channels']==6 else 'Stereo' for a in r['audio']])
        lines.append(f"| [{label}](movies/{group}.json) | {video['width']} × {video['height']} | {codec} | {audio} | {r['bytes']:,} | [{c['overall']['matched_percent']:.3f}%](camera/{group}.json) | {c['doorway']['matched_percent']:.3f}% | [CSV](camera/{group}.csv) |")
    lines.extend([
        '',
        'The edge percentages give the proportion of strong reference gradients matched in the same tracing cell or an adjacent one. This checks position, direction and contrast. It is not a percentage of identical pixels. The doorway range is 09004–09117. See [the drawing](../media/Comparisons/09100.svg) and [the technical guide](../agents.md).',
        '',
        '## Landscape web files compared with the masters',
        '',
        'The web encodes use different compression so each one can be downloaded as one MP4. This check compares all three YUV channels at the full active resolution. The reference for these scores is the corresponding higher-bitrate MP4. Higher PSNR indicates less average signal error. SSIM approaches 1 as local structures agree more closely.',
        '',
        '| Web edition | Active image | Pooled PSNR | Mean SSIM | Per-frame scores |',
        '| --- | ---: | ---: | ---: | --- |'
    ])
    for size in ['4k','8k']:
        score=read('web',size)
        if (score['frames']!=N or score['master_sha256']!=films[size][0]['sha256']
                or score['web_sha256']!=films['web-'+size][0]['sha256']):
            raise ValueError('Check native comparison for '+size)
        lines.append(f"| [{size.upper()}](web/{size}.json) | {score['active_width']} × {score['active_height']} | {score['pooled_psnr_db']:.3f} dB | {score['mean_ssim']:.6f} | [CSV](web/{size}.csv) |")
    lines.extend([
        '',
        f'The 8K web encode allocates more data to [five passages](web/8k-sections.json). All {replaced:,} [additional draws](web/8k-detail.csv) had the same SVG and raw pixel hashes as their master frames. The other {N-replaced:,} compressed pictures matched the initial web encode byte for byte. The final assembly preserved all {N:,} selected video packets in order.',
        '',
        compare_initial_web_encode(sections),
        '',
        '## Local detail in the 16K master',
        '',
        detail,
        '',
        measurement,
        '',
        '## Reading the evidence',
        '',
        '* [Frame index](frame-index.csv) gives the exact timestamp, layer, line, curve and contour counts, refinement passes, mean brightness errors, edge counts and file digest for every drawing. The first picture is 00000 and the final one is 11022.',
        '* [Vector proof](proof.json) summarizes the strict read of the saved shapes and the comparison of those shapes with the encoded 4K master. The picture path uses a flat background and filled contours, with no bitmap fallback.',
        f'* [Offline Chrome](rebuild/chrome.json) rendered the {N:,} standalone SVGs at 3840 × 1608 with its own SVG engine. The [frame table](rebuild/chrome.csv) contains {chrome["distinct_chrome_rgba_hashes"]:,} distinct full-size RGBA hashes. After the browser closed, the test compared 8 × 8 pixel averages with the decoded 4K movie. Mean absolute RGB error was {chrome["mean_rgb_mae"]:.3f} on a 0–255 scale. This is a visual check. The separate silent rebuild tests exact compressed bytes.',
        f'* [Raw image hashes](surfaces.csv) cover all five active picture sizes. Every size was painted from the saved vectors at least twice. The [repeatability check](surfaces.json) covers {surfaces["total_frames_painted"]:,} frame renders and found no differing hashes within a size. It covers the visible artwork before any video compression or margins.',
        '* [Audio checks](sound.json) compare the AAC decoder configuration and the timestamp, duration, byte count and payload of each packet against the assembled reference. Every full-size film has all 21,551 surround and 19,800 stereo packets. The preview carries stereo only.',
        '* [Doorway measurements](doorway.json) compare three areas of painted wood in frame 09100 with the supplied photographic example. The [visual comparison](../media/Comparisons/09100%20-%20Doorway%20Review.png) shows the early test above and the new drawing below, with the reference on the left.',
        '* The camera CSV files compare each export directly with the assembled camera reference. Edge counts use a 1536 × 644 grid. The in-place column requires the same cell. A gap is a connected group of unmatched samples. Its span measures the larger dimension in cells. The x and y columns locate the largest group. The reverse test counts edges in the render that the reference supports.',
        '* Luma correlation, absolute differences, motion and extra highlights use a separate 384 × 160 grid with an approximate HDR-to-SDR luminance mapping. An extra highlight is a sample below 208 in the reference and at least 235 in the export on a 0–255 scale. This measure can miss smaller details.',
        '* The CSV files in [movies](movies) compare other encodes with the 4K rotoscope. They are independent of the camera comparison. The sharp cut check flags motion above 17 in one picture pair and below 8 in the other. The repeat check flags a change below 0.01 when the corresponding comparison changes by more than 1.',
        '* No unexpected cuts or repeats were detected by those tests. Original motion blur, exposure differences across sources and simplified textures remain visible. Fine patterns, such as the overhead shot around frame 04742, can lose contrast. Individual close-ups were reviewed visually. Whole-film checks are automated.',
        '',
        '## Recheck a download',
        '',
        f'The [{TAG} release](release) covers {len(assets)} assets totaling {sum(a["bytes"] for a in assets.values()):,} bytes. [SHA256SUMS](release/SHA256SUMS) covers the individual archive and download bytes. The JSON manifests also cover the complete reassembled MP4s and the separate offline 16K file. The frame archives expand to {proof["geometry"]["bytes"]:,} SVG bytes.',
        '',
        'From the project root, run `python3 scripts/restore.py --check all` to check the assembled files, including each drawing, without accessing the network. See [the workflow](../agents.md) for repeatable decoding and source comparisons.'
    ])
    (CHECK/'README.md').write_text('\n'.join(lines)+'\n')
    print(len(assets),'assets,',len(films),'films,',N*len(films),'decoded frames')
if __name__=='__main__': main()
