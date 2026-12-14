#!/usr/bin/env python3
"""Compare H.264 samples from two MP4s with FFprobe and direct byte comparison.

This checker never invokes the drawing code. Audio, tags and the MP4 wrapper
are deliberately excluded. The order, configuration, times and all bytes of
each compressed picture must agree. Works with Python 3.11+ and FFprobe.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import subprocess as sp
import sys


def sha(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def probe(file):
    fields = ('stream=codec_name,width,height,pix_fmt,time_base,extradata_hash:'
              'packet=pts,dts,duration,pos,size,flags')
    cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_data_hash', 'sha256',
           '-show_entries', fields, '-of', 'json', file.resolve()]
    data = json.loads(sp.check_output(cmd))
    config, = data['streams']
    if (config['codec_name'], config['width'], config['height'], config['time_base']) != (
            'h264', 3840, 2160, '1/24000') or not config.get('extradata_hash'):
        raise ValueError('Unexpected 4K stream')
    packets = data['packets']
    if sorted(p['pts'] for p in packets) != list(range(0, 11023*1001, 1001)):
        raise ValueError('Unexpected picture count or timestamps')
    for pkt in packets:
        if pkt['duration'] != 1001 or int(pkt['size']) < 1:
            raise ValueError('Invalid packet')
    return config, packets


def read_packet(file, pkt):
    file.seek(int(pkt['pos']))
    block = file.read(int(pkt['size']))
    if len(block) != int(pkt['size']):
        raise ValueError('Truncated video sample')
    return block


def compare(release, rebuild):
    if release.samefile(rebuild):
        raise ValueError('Supply two different files')
    config, a = probe(release)
    other, b = probe(rebuild)
    totals = [hashlib.sha256(), hashlib.sha256()]
    rows = []
    total_bytes = 0
    with release.open('rb') as f, rebuild.open('rb') as g:
        for order, (p, q) in enumerate(zip(a, b, strict=True)):
            first = read_packet(f, p)
            second = read_packet(g, q)
            totals[0].update(first)
            totals[1].update(second)
            timing = all(p[k] == q[k] for k in ('pts', 'dts', 'duration', 'flags'))
            i = p['pts']//1001
            rows.append(dict(frame=i, decode_order=order, pts_24000=p['pts'], dts_24000=p['dts'],
                             duration_24000=p['duration'], bytes=len(first),
                             timing_and_flags_equal=int(timing), bytes_equal=int(first==second),
                             release_sha256=hashlib.sha256(first).hexdigest(),
                             rebuilt_sha256=hashlib.sha256(second).hexdigest()))
            total_bytes += len(first)
    rows.sort(key=lambda r: r['frame'])
    result = {
        'release_mp4_sha256': sha(release), 'silent_rebuild_mp4_sha256': sha(rebuild),
        'configuration': config, 'same_configuration': config == other,
        'pictures': len(rows), 'same_timing_and_flags': sum(r['timing_and_flags_equal'] for r in rows),
        'byte_identical_pictures': sum(r['bytes_equal'] for r in rows),
        'release_video_bytes': total_bytes,
        'release_video_sha256': totals[0].hexdigest(), 'rebuilt_video_sha256': totals[1].hexdigest(),
        'hash_scope': 'Concatenation of the H.264 sample payloads in decode order, without the MP4 wrapper or audio.',
        'comparison': 'Each pair was compared directly as bytes. The CSV is sorted by display frame.',
    }
    return result, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('release', type=Path)
    ap.add_argument('rebuild', type=Path)
    ap.add_argument('--table', type=Path)
    ap.add_argument('--summary', type=Path)
    args = ap.parse_args()
    result, rows = compare(args.release, args.rebuild)
    if args.table:
        with args.table.open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        result['table_sha256'] = sha(args.table)
    text = json.dumps(result, indent=2)
    if args.summary:
        args.summary.write_text(text+'\n')
    print(text)
    if not (result['same_configuration'] and
            result['same_timing_and_flags'] == result['byte_identical_pictures'] == 11023):
        sys.exit('Rebuild differs. See the per-picture report and compare the encoder and OS versions.')


if __name__ == '__main__':
    main()
