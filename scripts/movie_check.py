#!/usr/bin/env python3
"""Build a browser checker for the published movies and the isolated 4K encode.

The online and standalone versions contain file offsets and SHA-256 digests.
Neither version includes movie data. Regeneration checks the entire input files
and every H.264 sample against the independent byte comparison.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from compare_packets import probe
from inspector import write
from render import ROOT, N

SITE = ROOT / 'docs/proof/check'
INDEX = SITE / 'catalog.js'
PREFIX = 'const movieChecks = '
BLOCK = 8 * 1024**2
LABELS = {
    '4k': '4K landscape master',
    'silent': 'Silent 4K rebuild',
    '8k': '8K landscape master',
    '16k': '16K landscape master',
    '4k-portrait': '4K portrait',
    '8k-portrait': '8K portrait',
    'web-4k': '4K landscape web edition',
    'web-8k': '8K landscape web edition',
    'preview': 'HD preview',
}
PAIR = ('4k', 'silent')


def read(path):
    return json.loads((ROOT / path).read_text())


def records():
    result = read('checks/rebuild/result.json')
    if (result['byte_identical_pictures'] != N or result['same_timing_and_flags'] != N
            or not result['same_configuration'] or result['release_video_sha256'] != result['rebuilt_video_sha256']):
        raise ValueError('Incomplete 4K comparison')
    with (ROOT / 'checks/rebuild/packets.csv').open(newline='') as data:
        rows = sorted(csv.DictReader(data), key=lambda x: int(x['decode_order']))
    if (len(rows) != N or sorted(int(row['frame']) for row in rows) != list(range(N))
            or any(i != int(row['decode_order']) or row['bytes_equal'] != '1'
                   or row['release_sha256'] != row['rebuilt_sha256'] for i, row in enumerate(rows))):
        raise ValueError('Unexpected packet table')
    entries = {}
    for key, label in LABELS.items():
        if key == 'silent':
            entries[key] = dict(label=label, sha256=result['silent_rebuild_mp4_sha256'])
        else:
            info = read('checks/movies/' + key + '.json')
            if info['decoded_frames'] != N or not info['audio_decoded']:
                raise ValueError('Unverified movie ' + key)
            entries[key] = dict(label=label, sha256=info['sha256'], size=info['bytes'])
    if entries['4k']['sha256'] != result['release_mp4_sha256']:
        raise ValueError('4K master differs from the comparison')
    return entries, rows


def index_pair(paths, files, rows):
    """Keep corresponding coded pictures together, including the first and last MP4 bytes."""
    packets = [probe(paths[key])[1] for key in PAIR]
    pictures = []
    ends = [0, 0]
    for i, r in enumerate(rows):
        pos = []
        for k, stream in enumerate(packets):
            p = stream[i]
            at = int(p['pos'])
            if (int(p['pts']) != int(r['pts_24000']) or int(p['size']) != int(r['bytes'])
                    or int(p['dts']) != int(r['dts_24000']) or at < ends[k]):
                raise ValueError('Unexpected sample layout')
            pos.append(at)
            ends[k] = at + int(p['size'])
        pictures.append([int(r['frame']), *pos, int(r['bytes']), r['release_sha256']])
    # Each boundary contains the exclusive sample index and the two exclusive file offsets.
    limits = []
    previous = [0, 0]
    for i, (_, a, b, length, _) in enumerate(pictures):
        if i and max(a + length - previous[0], b + length - previous[1]) > BLOCK:
            limits.append((i, a, b))
            previous = [a, b]
    limits.append((len(rows), *(files[k]['size'] for k in PAIR)))
    return pictures, limits


def fingerprint(path, key, record, pictures, limits):
    paired = key in PAIR
    digest = hashlib.sha256()
    blocks = []
    cursor = first = 0
    if paired:
        column = PAIR.index(key) + 1
        boundary = ((row[0], row[column]) for row in limits)
    else:
        boundary = ((0, min(i + BLOCK, record['size'])) for i in range(0, record['size'], BLOCK))
    with path.open('rb') as source:
        for last, stop in boundary:
            if not 0 < stop - cursor <= 2 * BLOCK:
                raise ValueError('Invalid read size')
            data = source.read(stop - cursor)
            if len(data) != stop - cursor:
                raise ValueError('Truncated movie')
            digest.update(data)
            for sample in pictures[first:last]:
                at = sample[column] - cursor
                end = at + sample[3]
                if at < 0 or end > len(data) or hashlib.sha256(memoryview(data)[at:end]).hexdigest() != sample[4]:
                    raise ValueError('Changed video picture %05d' % sample[0])
            blocks.append([stop, last, hashlib.sha256(data).hexdigest()])
            cursor, first = stop, last
        if source.read(1) or cursor != record['size'] or digest.hexdigest() != record['sha256']:
            raise ValueError('Wrong movie ' + key)
    record['blocks'] = blocks
    print(key, cursor, 'bytes,', len(blocks), 'sections,', first, 'individual pictures checked', flush=True)


def validate(catalog, expected, rows):
    files = catalog['files']
    if files.keys() != expected.keys() or len({f['size'] for f in files.values()}) != len(files):
        raise ValueError('Movie identity or size ambiguity')
    pictures = catalog['pictures']
    if len(pictures) != len(rows):
        raise ValueError('Missing samples')
    for p, r in zip(pictures, rows, strict=True):
        if (p[0], p[3], p[4]) != (int(r['frame']), int(r['bytes']), r['release_sha256']):
            raise ValueError('Picture data differs from comparison')
    for key, required in expected.items():
        f = files[key]
        if any(f[k] != value for k, value in required.items()):
            raise ValueError('Wrong movie identity ' + key)
        start = first = 0
        for stop, end, sha in f['blocks']:
            if not 0 < stop - start <= 2 * BLOCK or len(bytes.fromhex(sha)) != 32:
                raise ValueError('Invalid section')
            if key in PAIR:
                if not first < end <= N:
                    raise ValueError('Invalid sample range')
                offset = PAIR.index(key) + 1
                prev = start
                for p in pictures[first:end]:
                    if not prev <= p[offset] or p[offset] + p[3] > stop or p[3] < 1:
                        raise ValueError('Sample crosses boundary')
                    prev = p[offset] + p[3]
            elif end:
                raise ValueError('Unexpected samples outside the paired files')
            start, first = stop, end
        if start != f['size'] or first != (N if key in PAIR else 0):
            raise ValueError('Incomplete check ' + key)
    if [b[1] for b in files[PAIR[0]]['blocks']] != [b[1] for b in files[PAIR[1]]['blocks']]:
        raise ValueError('Unpaired sections')


def standalone(catalog, destination):
    page = (SITE / 'index.html').read_text()
    css = (SITE / 'check.css').read_text()
    js = (SITE / 'check.js').read_text()
    if '</script' in (catalog + js).lower() or '</style' in css.lower():
        raise ValueError('Unsafe inline content')
    page = page.replace("style-src 'self'; script-src 'self'", "style-src 'unsafe-inline'; script-src 'unsafe-inline'")
    page = page.replace('<link rel="stylesheet" href="/proof/check/check.css">', '<style>' + css + '</style>')
    for file in ('catalog.js', 'check.js'):
        page = page.replace('<script defer src="/proof/check/' + file + '"></script>', '')
    page = page.replace('href="/proof/"', 'href="Inspect%20SVG%20frames.html"')
    page = page.replace('</body>', '<script>\n' + catalog + '\n' + js + '\n</script>\n</body>')
    if '<script defer' in page or '<link rel="stylesheet"' in page:
        raise ValueError('Incomplete standalone page')
    if destination.exists() and '<title>Free Bird · Check the movies</title>' not in destination.read_text():
        raise FileExistsError(destination)
    write(destination, page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--silent', type=Path, help='Isolated silent rebuild to index alongside the released movies')
    mode.add_argument('--from-catalog', action='store_true', help='Recreate just the offline page from a plain clone')
    parser.add_argument('--offline', type=Path, default=ROOT / 'Check the movies.html')
    args = parser.parse_args()
    expected, rows = records()
    if args.from_catalog:
        raw = INDEX.read_text()
        if not raw.startswith(PREFIX):
            raise ValueError('Missing checker index')
        catalog = json.loads(raw[len(PREFIX):])
        validate(catalog, expected, rows)
    else:
        files = {key: dict(rec) for key, rec in expected.items()}
        paths = {key: args.silent if key == 'silent' else ROOT / read('checks/movies/' + key + '.json')['file']
                 for key in files}
        files['silent']['size'] = args.silent.stat().st_size
        pictures, limits = index_pair(paths, files, rows)
        for key, record in files.items():
            fingerprint(paths[key], key, record, pictures, limits)
        catalog = dict(files=files, pictures=pictures)
        validate(catalog, expected, rows)
        raw = PREFIX + json.dumps(catalog, separators=(',', ':')) + '\n'
        write(INDEX, raw)
    standalone(raw, args.offline)
    print('Wrote', args.offline.name)


if __name__ == '__main__':
    main()
