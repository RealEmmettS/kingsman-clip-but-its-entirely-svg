#!/usr/bin/env python3
"""Build the online and standalone SVG inspectors without opening a movie or raster image."""
import argparse
from pathlib import Path
import csv
import hashlib
import json
from audit_svg import audit, COUNT

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT/'docs/proof'
FRAMES = ROOT/'media/Free Bird - SVG/Frames'
SAMPLES = [0, 2780, 9099, 9100, 9101, 11022]


def write(path, text):
    if path.is_symlink():
        raise ValueError('Unexpected symlink '+str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.new')
    with tmp.open('x', encoding='utf-8') as out:
        out.write(text)
    tmp.replace(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--offline', type=Path, default=ROOT/'Inspect SVG frames.html')
    ap.add_argument('--from-catalog', action='store_true',
                    help='Build the local page from the committed data, without the Frames directory')
    args = ap.parse_args()
    with (ROOT/'checks/frame-index.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    if [r['file'] for r in rows] != [f'{i:05d}.svg' for i in range(COUNT)]:
        raise ValueError('Wrong frame index')
    hashes = [r['sha256'] for r in rows]
    src = SITE/'drawings.js'
    prefix = 'const proofFiles = '
    if args.from_catalog:
        data = json.loads(src.read_text().removeprefix(prefix))
        if data['hashes'] != hashes or sorted(map(int, data['samples'])) != SAMPLES:
            raise ValueError('Wrong catalog')
        samples = data['samples']
    else:
        samples = {str(n): (FRAMES/f'{n:05d}.svg').read_text() for n in SAMPLES}
    for n in SAMPLES:
        data = samples[str(n)].encode('ascii')
        paths, contours, _ = audit(data, n)
        if (hashlib.sha256(data).hexdigest(), paths, contours) != (
                hashes[n], int(rows[n]['paths']), int(rows[n]['contours'])):
            raise ValueError('Wrong drawing '+str(n))
    drawings = prefix+json.dumps(dict(hashes=hashes, samples=samples), indent=1)+'\n'
    if not args.from_catalog:
        write(src, drawings)
    html = (SITE/'index.html').read_text()
    html = html.replace('href="/proof/check/"', 'href="Check%20the%20movies.html"')
    css = (SITE/'inspect.css').read_text()
    js = (SITE/'inspect.js').read_text()
    if '</script' in drawings.lower() or '</script' in js.lower() or '</style' in css.lower():
        raise ValueError('Unsafe inline content')
    html = html.replace("style-src 'self'; script-src 'self'", "style-src 'unsafe-inline'; script-src 'unsafe-inline'")
    html = html.replace('<link rel="stylesheet" href="/proof/inspect.css">', '<style>'+css+'</style>')
    html = html.replace('<script defer src="/proof/drawings.js"></script>', '')
    html = html.replace('<script defer src="/proof/inspect.js"></script>', '')
    html = html.replace('</body>', '<script>\n'+drawings+'\n</script>\n<script>\n'+js+'\n</script>\n</body>')
    if '<script defer' in html or '<link rel="stylesheet"' in html:
        raise ValueError('Failed to inline the inspector')
    if args.offline.exists() and '<title>Free Bird · Inspect the SVGs</title>' not in args.offline.read_text():
        raise FileExistsError(args.offline)
    write(args.offline, html)
    print(args.offline.name, '·', len(hashes), 'file hashes ·', len(samples), 'standalone drawings')


if __name__ == '__main__':
    main()
