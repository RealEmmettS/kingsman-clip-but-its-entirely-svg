#!/usr/bin/env python3
"""Repeat raw SVG paints and compare per-frame hashes before video encoding."""
from pathlib import Path
import argparse
import csv
import json
import os
import re
import subprocess as sp
import tempfile

from render import ROOT, PROJECT, FRAMES, LENGTH, N, audit, digest

WORK = ROOT/'work'
CACHE = WORK/'proof-extra'
TABLE = ROOT/'checks/surfaces.csv'
SUMMARY = TABLE.with_suffix('.json')
SIZES = {'4k': (3840, 1608), '8k': (7680, 3216), '16k': (15360, 6432),
         '4k-portrait': (2160, 904), '8k-portrait': (4320, 1808)}
HASH = re.compile('[0-9a-f]{64}')
FIELDS = ['frame', 'svg_sha256', *(key+'_bgra_sha256' for key in SIZES)]


def load(file):
    with file.open(newline='') as fp:
        return list(csv.DictReader(fp))


def write(file, fields, rows):
    tmp = file.with_suffix('.tmp')
    with tmp.open('w', newline='') as fp:
        out = csv.DictWriter(fp, fieldnames=fields, lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
    tmp.replace(file)


def inventory():
    rows = load(PROJECT/'Checks/integrity.csv')
    if [int(row['frame']) for row in rows] != list(range(N)):
        raise ValueError('Invalid SVG inventory')
    return rows


def paint(profile, workers, manifest, limit=N, start_at=0):
    """Make a second draw with no encoder or frame-sized scratch files."""
    if start_at % LENGTH or not 0 <= start_at < limit <= N:
        raise ValueError('Choose the beginning of a 480-picture batch')
    exe = ROOT/'build/svg_worker'
    if not exe.exists():
        sp.run(['bash', ROOT/'render/build.sh'], check=True)
    scale = int(profile.split('k')[0])//4
    directory = CACHE/profile
    directory.mkdir(exist_ok=True, parents=True)
    portrait = ['--portrait'] if profile.endswith('-portrait') else []
    for start in range(start_at, limit, LENGTH):
        count = min(LENGTH, limit-start)
        dst = directory/f'{start:05d}.csv'
        if dst.exists():
            audit(dst, start, count, manifest)
            for pos in range(start, start+count):
                if digest(FRAMES/f'{pos:05d}.svg') != manifest[pos]['sha256']:
                    raise ValueError(f'SVG changed at {pos:05d}')
            continue
        print(profile, 'redrawing', start, 'through', start+count-1, flush=True)
        with tempfile.TemporaryDirectory(dir=directory) as td:
            lanes = min(workers, count)
            files = [Path(td)/f'{k}.csv' for k in range(lanes)]
            jobs = []
            try:
                for k, name in enumerate(files):
                    n = len(range(k, count, lanes))
                    cmd = [exe, FRAMES, str(scale), str(start+k), str(n), str(lanes), name, *portrait]
                    jobs.append(sp.Popen(cmd, stdout=sp.DEVNULL))
                for proc in jobs:
                    if proc.wait():
                        raise RuntimeError(f'Redraw failed at batch {start}')
                rows = sorted((r for f in files for r in load(f)), key=lambda r: int(r['frame']))
                candidate = Path(td)/'batch.csv'
                write(candidate, list(rows[0]), rows)
                audit(candidate, start, count, manifest)
                # A worker on another batch may have caught up. Accept only identical evidence.
                try:
                    os.link(candidate, dst)
                except FileExistsError:
                    if digest(candidate) != digest(dst):
                        raise ValueError(f'Conflicting results at {start:05d}')
            finally:
                for proc in jobs:
                    if proc.poll() is None:
                        proc.terminate()
                    proc.wait()
    print(profile, 'checked batches from', start_at, 'through', limit-1, flush=True)


def rows_from(source, manifest):
    if source.is_dir():
        rows = []
        for i in range(0, N, LENGTH):
            file = source/f'{i:05d}.csv'
            audit(file, i, min(N-i, LENGTH), manifest)
            rows.extend(load(file))
    else:
        audit(source, 0, N, manifest)
        rows = load(source)
    for i, row in enumerate(rows):
        if not HASH.fullmatch(row['bgra_sha256']):
            raise ValueError(f'{source}, bad surface hash at {i:05d}')
    return rows


def compare(profile, sources, manifest):
    base = rows_from(sources[0], manifest)
    for src in sources[1:]:
        other = rows_from(src, manifest)
        different = [f'{i:05d}' for i, (a, b) in enumerate(zip(base, other)) if a != b]
        if different:
            raise ValueError(f'{profile} differs in {len(different)} frames between {sources[0]} and {src}. '
                             f'First differences {different[:15]}')
    print(profile, N, 'frames match in', len(sources), 'independent paints', flush=True)
    return [row['bgra_sha256'] for row in base]


def inputs(master):
    return {
        '4k': [master, WORK/'proof/drawings.csv', WORK/'web-4k/1.csv', WORK/'web-4k/2.csv'],
        '8k': [WORK/'release/8K', WORK/'web-8k/web.csv'],
        '16k': [WORK/'release/16K', CACHE/'16k'],
        '4k-portrait': [WORK/'portrait-4K/drawings.csv', CACHE/'4k-portrait'],
        '8k-portrait': [WORK/'portrait-8K/drawings.csv', CACHE/'8k-portrait'],
    }


def record(master, manifest):
    files = inputs(master)
    values = {k: compare(k, v, manifest) for k, v in files.items()}
    rows = [dict(zip(FIELDS, [i, entry['sha256'], *(values[key][i] for key in SIZES)]))
            for i, entry in enumerate(manifest)]
    write(TABLE, FIELDS, rows)
    summary = {
        'frames': N, 'format': 'BGRA, 8 bits per channel, alpha 255, top to bottom, no row padding',
        'area': 'Active picture only, before video conversion, letterbox or portrait background',
        'profiles': {key: {'pixels': list(size), 'matching_passes': len(files[key])}
                     for key, size in SIZES.items()},
        'total_frames_painted': N*sum(map(len, files.values())),
        'different_surfaces': 0, 'sha256': digest(TABLE)
    }
    SUMMARY.write_text(json.dumps(summary, indent=2)+'\n')


def check():
    config = json.loads(SUMMARY.read_text())
    rows = load(TABLE)
    if (len(rows) != N or list(rows[0]) != FIELDS or digest(TABLE) != config['sha256']
            or config['frames'] != N or config['different_surfaces'] != 0):
        raise ValueError('Incomplete surface inventory')
    for key, size in SIZES.items():
        spec = config['profiles'][key]
        if spec['pixels'] != list(size) or spec['matching_passes'] < 2:
            raise ValueError('Missing repeat draw for '+key)
    if config['total_frames_painted'] != N*sum(v['matching_passes'] for v in config['profiles'].values()):
        raise ValueError('Wrong repeat count')
    for i, (row, frame) in enumerate(zip(rows, inventory())):
        if (int(row['frame']) != i or row['svg_sha256'] != frame['sha256'] or
                not all(HASH.fullmatch(row[key]) for key in FIELDS[2:])):
            raise ValueError(f'Invalid record at {i:05d}')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    draw = sub.add_parser('redraw', help='Run an independent paint into the resumable work/proof-extra cache')
    draw.add_argument('profiles', choices=list(SIZES), nargs='+')
    draw.add_argument('--workers', type=int, default=2, choices=range(1, 15))
    draw.add_argument('--start-at', type=int, default=0, choices=range(0,N,LENGTH),
                      metavar='FRAME', help='Start at a batch boundary, a multiple of 480')
    draw.add_argument('--compare', action='store_true', help='Compare the new results to the published hashes')
    pair = sub.add_parser('compare', help='Compare two or more CSVs or chunk directories for one profile')
    pair.add_argument('profile', choices=list(SIZES))
    pair.add_argument('sources', type=Path, nargs='+')
    save = sub.add_parser('record', help='Publish hashes from the completed production passes')
    save.add_argument('master', type=Path, help='Path to the full-size 4K redraw CSV')
    sub.add_parser('check', help='Verify the published inventory without redrawing')
    a = p.parse_args()
    manifest = inventory()
    if a.action == 'redraw':
        expected = check() if a.compare else None
        for profile in a.profiles:
            paint(profile, a.workers, manifest, start_at=a.start_at)
            if expected:
                new = rows_from(CACHE/profile, manifest)
                diffs = [i for i, row in enumerate(new)
                         if row['bgra_sha256'] != expected[i][profile+'_bgra_sha256']]
                if diffs:
                    raise ValueError(f'{len(diffs)} drawing differences in {profile}, first indices {diffs[:15]}')
                print(profile, N, 'frames match the published surface hashes')
    elif a.action == 'compare':
        if len(a.sources) < 2:
            p.error('Supply at least two sources')
        compare(a.profile, a.sources, manifest)
    else:
        if a.action == 'record':
            record(a.master, manifest)
        print(len(check()), 'frame records verified for', len(SIZES), 'sizes')


if __name__ == '__main__':
    main()
