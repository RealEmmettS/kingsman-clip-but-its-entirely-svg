#!/usr/bin/env python3
"""Verify the live static player and its links against this release checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT/'docs'
FORMATS = {
    'text/html': ['.html'],
    'text/css': ['.css'],
    'text/javascript': ['.js'],
    'application/javascript': ['.js'],
    'image/svg+xml': ['.svg']
}
MOVIES = [
    ('landscape', '4K', 'web-4k'), ('landscape', '8K', 'web-8k'),
    ('landscape', 'HD', 'preview'), ('portrait', '4K', '4k-portrait'),
    ('portrait', '8K', '8k-portrait')
]


def catalog():
    text = (SITE/'media.js').read_text()
    data = json.loads(text.split('export const media = ', 1)[1])
    if {(k, q) for k, group in data.items() for q in group} != {(k, q) for k, q, _ in MOVIES}:
        raise ValueError('Missing or unexpected player edition')
    for layout, quality, key in MOVIES:
        asset = data[layout][quality]
        record = json.loads((ROOT/f'checks/release/{key}.json').read_text())
        verified = json.loads((ROOT/f'checks/movies/{key}.json').read_text())
        video = verified['video']
        part, = record['assets']
        path = f"https://github.com/{record['repository']}/releases/download/{record['release']}/{part['name']}"
        if asset.get('download', asset['url']) != path:
            raise ValueError('Wrong download URL for '+key)
        for field in ('bytes', 'sha256'):
            if not asset[field] == record[field] == part[field] == verified[field]:
                raise ValueError(f'{key} mismatched {field}')
        if (asset['width'], asset['height']) != (video['width'], video['height']):
            raise ValueError('Wrong display size for '+key)
        if asset['codec'] != {'h264': 'H.264', 'hevc': 'HEVC'}[video['codec_name']]:
            raise ValueError('Wrong codec for '+key)
        if not verified['audio_decoded'] or verified['decoded_frames'] != 11023:
            raise ValueError('Incomplete verification for '+key)
    return data


def fetch(url, expected):
    for i in range(4):
        try:
            req = Request(url, headers={'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache'})
            with urlopen(req, timeout=30) as response:
                data = response.read(len(expected)+1)
                if response.status != 200 or data != expected:
                    raise ValueError('Unexpected public bytes at '+url)
                return response.headers
        except (OSError, ValueError):
            if i == 3:
                raise
            time.sleep(2**i)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', help='Public HTTPS production URL. Omit to check the catalog offline.')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = {'editions': catalog(), 'files': {}}
    if args.url:
        base = args.url.rstrip('/')+'/'
        if urlsplit(base).scheme != 'https' or not urlsplit(base).hostname:
            raise ValueError('Supply a public HTTPS URL')
        result.update(url=base, commit=subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip())
        for p in sorted(SITE.rglob('*')):
            if not p.is_file() or p.name.startswith('.'):
                continue
            name = p.relative_to(SITE).as_posix()
            data = p.read_bytes()
            headers = fetch(urljoin(base, '' if name == 'index.html' else name), data)
            mime = headers.get_content_type()
            if p.suffix not in FORMATS.get(mime, []):
                raise ValueError(f'Wrong type for {name} ({mime})')
            if name == 'index.html':
                policy = headers.get('Content-Security-Policy', '')
                if "default-src 'self'" not in policy or 'media-src' not in policy:
                    raise ValueError('Missing player content policy')
                result['content_policy'] = policy
            result['files'][name] = dict(bytes=len(data), mime=mime, sha256=hashlib.sha256(data).hexdigest())
            print('Verified', name, len(data), flush=True)
        # Only the docs folder should be accessible at the web origin.
        try:
            with urlopen(urljoin(base, 'scripts/restore.py'), timeout=30) as response:
                raise ValueError(f'Unexpected response outside the static directory ({response.status})')
        except HTTPError as error:
            if error.code != 404:
                raise
            result['source_path_http_status'] = error.code
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2)+'\n')
    print('Verified all five media entries and', len(result['files']), 'public files')


if __name__ == '__main__':
    main()
