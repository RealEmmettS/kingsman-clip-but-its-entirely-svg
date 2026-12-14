#!/usr/bin/env python3
"""Repaint selected 16K passages and remove inter-picture prediction inside them.

The input is the first 16K export from render.py. This program never opens the
camera movie. Unchanged HEVC samples are copied without transcoding. Replacements
are fresh SVG renders, verified against the uncompressed pixel hashes.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import time

from render import BINARY, FRAMES, N, ROOT, digest, mux, verify_video

DETAIL = ROOT/'checks/detail16'
SETTINGS = ('frame-threads=2:pools=9:rc-lookahead=5:bframes=2:ref=2:colorprim=bt709:'
            'transfer=bt709:colormatrix=bt709:range=limited:open-gop=0')
FILTER = ('scale=out_color_matrix=bt709:out_range=tv:flags=bicubic,format=yuv420p10le,'
          'pad=15360:8640:0:1104,setsar=1')


def note(*items):
    print(time.strftime('%T'), *items, flush=True)


def table(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def metadata(path, count, expected_header=None):
    verify_video(path, 4, count)
    query = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-of', 'json']
    stream = json.loads(sp.check_output(query + ['-show_data_hash', 'sha256', '-show_entries',
                        'stream=has_b_frames,extradata_hash,codec_tag_string', path]))['streams'][0]
    if stream['codec_tag_string'] != 'hvc1' or stream['has_b_frames'] != 2:
        raise ValueError('Unexpected HEVC configuration in '+str(path))
    header = stream['extradata_hash']
    if expected_header and expected_header != header:
        raise ValueError('Different decoder initialization data in '+str(path))
    packets = json.loads(sp.check_output(query + ['-show_entries', 'packet=pts,dts,pos,size,flags',
                                                   path]))['packets']
    if len(packets) != count:
        raise ValueError('Wrong packet count')
    # Presentation order differs from decoding order on the original B pictures.
    for i, p in enumerate(packets):
        if p['dts'] != (i-2)*1001:
            raise ValueError(f'Decode time changed in {path} at {i}')
    return header, packets


def sample(f, packet):
    f.seek(int(packet['pos']))
    data = f.read(int(packet['size']))
    if len(data) != int(packet['size']):
        raise ValueError('Truncated sample')
    return data


def idr(data):
    offset = 0
    types = set()
    while offset+4 < len(data):
        length = int.from_bytes(data[offset:offset+4], 'big')
        if length < 2:
            raise ValueError('Malformed NAL unit')
        types.add((data[offset+4] >> 1) & 63)
        offset += 4 + length
    return offset == len(data) and bool(types & {19, 20})


def packet_table(path, packets, first=0, intra=False):
    result = []
    with path.open('rb') as f:
        for pos, p in enumerate(packets):
            data = sample(f, p)
            if pos == 0 or intra:
                if p['pts'] != pos*1001 or 'K' not in p['flags'] or not idr(data):
                    raise ValueError(f'Expected independent picture {first+pos} in {path}')
            result.append((p['pts'] + first*1001, p['dts'] + first*1001,
                           p['flags'], len(data), hashlib.sha256(data).hexdigest()))
    return result


def validate_ranges(spec, packets):
    end = 0
    for start, stop in spec:
        if not end <= start < stop <= len(packets):
            raise ValueError('Check order and range')
        # A prefix may end between two groups of B pictures. All presentation
        # times preceding the cut must have been emitted by then.
        for boundary in (start, stop):
            if sorted(p['pts'] for p in packets[:boundary]) != list(range(0, boundary*1001, 1001)):
                raise ValueError(f'Decode reordering across frame {boundary}')
        if stop < len(packets) and 'K' not in packets[stop]['flags']:
            raise ValueError(f'Unchanged video must resume at a keyframe, got {stop}')
        end = stop


def paint(work, start, stop, surfaces, header, reuse):
    count = stop-start
    dst = work/f'i{start}'
    dst.mkdir(parents=True, exist_ok=True)
    audit = dst/'drawings.csv'
    video = dst/'video.mp4'
    if not video.exists():
        note('Drawing frame', start, 'through', stop-1)
        draw = [BINARY, FRAMES, '4', str(start), str(count), '3', audit]
        temp = dst/'partial.mp4'
        encode = ['ffmpeg', '-nostdin', '-v', 'info', '-nostats', '-xerror', '-y',
                  '-filter_threads', '4', '-f', 'rawvideo', '-video_size', '15360x6432',
                  '-pixel_format', 'bgra', '-framerate', '24000/1001', '-i', 'pipe:0', '-an',
                  '-vf', FILTER, '-c:v', 'libx265', '-preset', 'superfast', '-crf', '14',
                  '-x265-params', SETTINGS, '-tag:v', 'hvc1', '-color_primaries', 'bt709',
                  '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', '-g', '72',
                  '-force_key_frames', 'expr:gte(n,0)', '-forced-idr', '1', '-fps_mode', 'passthrough',
                  '-video_track_timescale', '24000', '-movflags', '+write_colr', '-stats_period', '5',
                  '-progress', dst/'progress', temp]
        with ((dst/'draw.log').open('w') as log, (dst/'encode.log').open('w') as enc_log,
              sp.Popen(draw, stdout=sp.PIPE, stderr=log) as proc):
            try:
                sp.run(encode, stdin=proc.stdout, stderr=enc_log, check=True)
            finally:
                proc.stdout.close()
            if proc.wait():
                raise RuntimeError('SVG reader failed')
        verify_video(temp, 4, count)
        temp.rename(video)
    elif not reuse:
        raise FileExistsError(f'{video} already exists. Use an empty working directory or --reuse.')
    rows = table(audit)
    if len(rows) != count:
        raise ValueError('Incomplete drawings table')
    for i, r in enumerate(rows, start):
        s = surfaces[i]
        if (int(r['frame']) != i or int(s['frame']) != i or r['sha256'] != s['svg_sha256']
                or r['bgra_sha256'] != s['16k_bgra_sha256'] or digest(FRAMES/f'{i:05d}.svg') != r['sha256']):
            raise ValueError(f'Changed 16K artwork at {i:05d}')
    _, packets = metadata(video, count, header)
    result = packet_table(video, packets, start, intra=True)
    note('Checked', count, 'new full-size renders and independent HEVC pictures')
    return video, result, rows


def keep(source, path, first, end, header, original):
    note('Copying original samples', first, 'through', end-1)
    sp.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-n', '-ss', f'{first*1001/24000:.9f}',
            '-i', source, '-map', '0:v:0', '-frames:v', str(end-first), '-map_chapters', '-1',
            '-map_metadata', '-1', '-c', 'copy', '-tag:v', 'hvc1', '-video_track_timescale', '24000',
            '-movflags', '+write_colr', path], check=True)
    _, packets = metadata(path, end-first, header)
    if packet_table(path, packets, first) != original[first:end]:
        raise ValueError(f'Unchanged samples differ at {first}')


def assemble(args):
    work = args.work.resolve()
    directory = work/'assembly'
    directory.mkdir(parents=True, exist_ok=True)
    spec = json.loads(args.ranges.read_text())
    ranges = spec['ranges']
    if not ranges:
        raise ValueError('Supply the replacement ranges')
    surfaces = table(ROOT/'checks/surfaces.csv')
    if len(surfaces) != N:
        raise ValueError('Incomplete surface index')
    header, packets = metadata(args.source, N)
    validate_ranges(ranges, packets)
    sections = {}
    for first, end in ranges:
        sections[first] = paint(work, first, end, surfaces, header, args.reuse)
    if args.draw_only:
        return
    if args.output.exists():
        raise FileExistsError(args.output)
    original = packet_table(args.source, packets)
    expected = original.copy()
    redraws, results = [], []
    with tempfile.TemporaryDirectory(dir=directory) as td:
        temp = Path(td)
        files = []
        cursor = 0
        for first, end in ranges:
            if first > cursor:
                path = temp/f'keep-{cursor}.mp4'
                keep(args.source, path, cursor, first, header, original)
                files.append((path, first-cursor))
            video, replacement, rows = sections[first]
            path = temp/f'new-{first}.mp4'
            os.link(video, path)
            files.append((path, end-first))
            expected[first:end] = replacement
            redraws.extend(rows)
            results.append(dict(first=first, end=end, frames=end-first, video_sha256=digest(video)))
            cursor = end
        if cursor < N:
            path = temp/f'keep-{cursor}.mp4'
            keep(args.source, path, cursor, N, header, original)
            files.append((path, N-cursor))
        mux(temp, 4, files, args.output)
    _, final = metadata(args.output, N, header)
    if packet_table(args.output, final) != expected:
        raise ValueError('Encoded sample bytes or timing changed during assembly')
    new = directory/'drawings.csv'
    with new.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(redraws[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(redraws)
    receipt = dict(initial_sha256=digest(args.source), final_sha256=digest(args.output),
                   hevc_configuration=header, frames=N, verified_muxed_samples=len(expected),
                   replacement_frames=len(redraws), original_samples_retained=N-len(redraws),
                   replacement_drawings_sha256=digest(new), replacements=results)
    (directory/'assembly.json').write_text(json.dumps(receipt, indent=2)+'\n')
    note('Confirmed', N, 'samples including', len(redraws), 'independent new pictures')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path, help='First 16K render')
    ap.add_argument('output', type=Path, help='New 16K file')
    ap.add_argument('--ranges', type=Path, default=DETAIL/'sections.json')
    ap.add_argument('--work', type=Path, default=ROOT/'work/refine16')
    ap.add_argument('--reuse', action='store_true', help='Recheck completed sections in this work directory')
    ap.add_argument('--draw-only', action='store_true', help='Stop after verifying the selected sections')
    assemble(ap.parse_args())
