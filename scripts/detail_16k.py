#!/usr/bin/env python3
"""Choose clean 16K edit boundaries and verify the effect of the replacement pictures."""
import argparse
import json
from pathlib import Path
from refine_16k import DETAIL, N, ROOT, digest, metadata, table, validate_ranges


def load_frames(path):
    rows = table(path)
    if [int(row['frame']) for row in rows] != list(range(N)):
        raise ValueError('Incomplete or unordered frame list in '+str(path))
    return rows


def local_tests(row):
    return {
        'mean over 4x4': float(row['b4']) > 13,
        'mean over 8x8': float(row['b8']) > 8,
        'peak': int(row['peak']) >= 38,
        'samples above 32': int(row['over32']) > 10,
    }


def suspect(row, eight, sixteen):
    """Return reasons for reviewing an image. These are screening thresholds."""
    def extra(frame):
        return int(frame['render_edges']) - int(frame['supported_edges'])
    tests = {
        **local_tests(row),
        'excess edge samples': extra(sixteen) - extra(eight) > 150,
        'excess edge span': int(sixteen['largest_extra']) - int(eight['largest_extra']) >= 20,
    }
    return [reason for reason, flagged in tests.items() if flagged]


def identify(scan, eight, sixteen):
    return {str(i): reasons for i, values in enumerate(zip(scan, eight, sixteen, strict=True))
            if (reasons := suspect(*values))}


def select(packets, flagged):
    """Extend each hit to the next closed group, backing up for reordered pictures."""
    keys = [i for i, p in enumerate(packets) if 'K' in p['flags']] + [len(packets)]
    if keys[0]:
        raise ValueError('No starting keyframe')
    spans = []
    for a, b in zip(keys, keys[1:]):
        hits = [i for i in range(a, b) if str(i) in flagged]
        if not hits:
            continue
        def boundary(first):
            while first > a and any(p['pts'] >= first*1001 for p in packets[a:first]):
                first -= 1
            return first
        # Keep both complete groups that were re-rendered for the initial visual test.
        first = a if a in (3312, 5496) else boundary(min(hits))
        if b - first < 4:
            first = boundary(max(a, first-3))
        spans.append([first, b])
    validate_ranges(spans, packets)
    return spans


def plan(source, scan, initial_camera, eight_camera):
    before = load_frames(scan)
    flagged = identify(before, load_frames(eight_camera), load_frames(initial_camera))
    header, packets = metadata(source, N)
    return dict(initial_sha256=digest(source), hevc_configuration=header,
                before_sha256=digest(scan), initial_camera_sha256=digest(initial_camera),
                eight_camera_sha256=digest(eight_camera), ranges=select(packets, flagged),
                reviewed_frames=sorted(map(int, flagged)), triggers=flagged)


def check(surfaces, film_sha, folder=DETAIL):
    spec = json.loads((folder/'sections.json').read_text())
    assembly = json.loads((folder/'assembly.json').read_text())
    if (assembly['final_sha256'] != film_sha or assembly['initial_sha256'] != spec['initial_sha256']
            or assembly['hevc_configuration'] != spec['hevc_configuration']
            or assembly['verified_muxed_samples'] != N or assembly['frames'] != N):
        raise ValueError('Mismatched 16K assembly')
    eight = ROOT/'checks/camera/8k.csv'
    for name, path in [('before', folder/'before.csv'), ('eight_camera', eight),
                       ('initial_camera', folder/'initial-camera.csv')]:
        if digest(path) != spec[name+'_sha256']:
            raise ValueError('Changed measurements in '+str(path))
    before, after = (load_frames(folder/(name+'.csv')) for name in ('before', 'after'))
    eight_rows = load_frames(eight)
    flags = identify(before, eight_rows, load_frames(folder/'initial-camera.csv'))
    if not flags or flags != spec['triggers'] or sorted(map(int, flags)) != spec['reviewed_frames']:
        raise ValueError('Review list differs from the measurements')
    draws = table(folder/'drawings.csv')
    if digest(folder/'drawings.csv') != assembly['replacement_drawings_sha256']:
        raise ValueError('Changed drawings table')
    changed = []
    end = 0
    for item, span in zip(assembly['replacements'], spec['ranges'], strict=True):
        start, stop = span
        if (not end <= start < stop <= N or (item['first'], item['end']) != (start, stop)
                or item['frames'] != stop-start or not any(str(i) in flags for i in range(start, stop))):
            raise ValueError('Invalid edit range at '+str(start))
        changed.extend(range(start, stop))
        end = stop
    if (len(changed) != assembly['replacement_frames'] or N-len(changed) != assembly['original_samples_retained']
            or not set(spec['reviewed_frames']).issubset(changed)):
        raise ValueError('Unexpected number of 16K pictures')
    for i, draw in zip(changed, draws, strict=True):
        if (int(draw['frame']) != i or draw['sha256'] != surfaces[i]['svg_sha256']
                or draw['bgra_sha256'] != surfaces[i]['16k_bgra_sha256']):
            raise ValueError(f'Inconsistent 16K surface for frame {i:05d}')
    untouched = set(range(N)).difference(changed)
    for i in untouched:
        if before[i] != after[i]:
            raise ValueError(f'Unexpected 16K measurement change outside edits at {i:05d}')
    remaining = identify(after, eight_rows, load_frames(ROOT/'checks/camera/16k.csv'))
    if remaining:
        raise ValueError('Check remaining local differences '+str(remaining)[:520])
    control = load_frames(ROOT/'checks/movies/8k-detail.csv')
    if any(any(local_tests(row).values()) for row in control):
        raise ValueError('Review the local differences in the 8K master')
    def largest(frames):
        return max(float(row['b4']) for row in frames)
    return (
        f'The [first scan](detail16/before.csv) flagged {len(flags):,} pictures for review. '
        f'The correction covers {len(spec["ranges"])} [passages](detail16/sections.json), including '
        f'the dark patch on the right wall in frame 05497. The [drawing hashes](detail16/drawings.csv) '
        f'confirm that all {len(changed):,} re-rendered pictures matched the original 16K surfaces. '
        f'Each uses independent HEVC compression. The [assembly log](detail16/assembly.json) accounts for '
        f'the other {len(untouched):,} unchanged samples and checks all {N:,} timed pictures.',
        f'The largest average luma difference over any aligned 4 × 4 block fell from {largest(before):.2f} '
        f'to {largest(after):.2f} in the [final scan](detail16/after.csv). Both scans compare the active '
        'picture with the decoded 4K master on a 1536 × 644 grid, in 8-bit limited-range luma values. '
        f'The same [measurement on the 8K master](movies/8k-detail.csv) peaked at {largest(control):.2f}. '
        'A second test checks for extra edges against the camera reference, using the 8K master for context. '
        'No final frame crossed the [review thresholds](../agents.md#checking-local-detail-in-the-16k-master). '
        'Small errors and fine texture changes can still escape these tests.'
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Initial 16K movie')
    parser.add_argument('scan', type=Path, help='CSV generated by compare_detail.py from the initial movie')
    parser.add_argument('output', type=Path, help='New JSON file containing the edit instructions')
    parser.add_argument('--initial-camera', type=Path, default=DETAIL/'initial-camera.csv')
    parser.add_argument('--eight-camera', type=Path, default=ROOT/'checks/camera/8k.csv')
    args = parser.parse_args()
    record = plan(args.source, args.scan, args.initial_camera, args.eight_camera)
    with args.output.open('x') as f:
        json.dump(record, f, indent=2)
        f.write('\n')
    print(len(record['triggers']), 'flagged pictures in', len(record['ranges']), 'passages')
