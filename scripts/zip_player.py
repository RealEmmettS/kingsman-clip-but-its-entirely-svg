#!/usr/bin/env python3
"""Make or verify a self-contained ZIP64 copy of the offline SVG player."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from package import PLAYER, REPORT, GROUPS, N, checksum


def catalog():
    with (PLAYER/'Checks/integrity.csv').open() as f:
        rows = list(csv.DictReader(f))
    if [int(r['frame']) for r in rows] != list(range(N)):
        raise ValueError('Incomplete drawing inventory')
    files = {PLAYER/f'Frames/{i:05d}.svg': (int(r['bytes']), r['sha256']) for i, r in enumerate(rows)}
    for key in ('preview', 'stereo', 'surround'):
        movie = GROUPS[key][0]
        spec = json.loads((REPORT/(key+'.json')).read_text())
        files[movie] = (spec['bytes'], spec['sha256'])
    for name in ('Free Bird.svg', 'Read Me.txt', 'Checks/About the checks.txt', 'Checks/Audio.txt',
                 'Checks/closed-paths.csv', 'Checks/edge-checks.csv', 'Checks/integrity.csv',
                 'Checks/quality.csv', 'Checks/render-checks.csv'):
        item = PLAYER/name
        files[item] = (item.stat().st_size, checksum(item))
    for path, (length, _) in files.items():
        if path.is_symlink() or not path.is_file() or path.stat().st_size != length:
            raise ValueError('Missing or unexpected file '+str(path))
    return {str(path.relative_to(PLAYER.parent)): record for path, record in files.items()}


def verify(path, files):
    with ZipFile(path) as z:
        if sorted(z.namelist()) != sorted(files):
            raise ValueError('Archive inventory differs')
        for i, (name, (size, expected)) in enumerate(files.items(), 1):
            if size != z.getinfo(name).file_size:
                raise ValueError('Incorrect file size '+name)
            with z.open(name) as f:
                h = hashlib.sha256()
                for chunk in iter(lambda: f.read(2**20), b''):
                    h.update(chunk)
                if h.hexdigest() != expected:
                    raise ValueError('Archive mismatch '+name)
            if i % 1000 == 0:
                print('Checked', i, flush=True)
    print('Verified', len(files), 'files,', sum(row[0] for row in files.values()), 'bytes before compression')


def create(path, files):
    if path.exists() or path.is_symlink():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix='.partial', delete=False) as temp:
        partial = Path(temp.name)
    try:
        with ZipFile(partial, 'w', ZIP_DEFLATED, allowZip64=True, compresslevel=2) as z:
            for i, name in enumerate(files, 1):
                method = ZIP_STORED if name.endswith(('.mp4', '.m4a')) else ZIP_DEFLATED
                z.write(PLAYER.parent/name, name, compress_type=method)
                if i % 1000 == 0:
                    print('Packed', i, flush=True)
        verify(partial, files)
        os.link(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('--check', action='store_true', help='Read and verify an existing archive')
    a = p.parse_args()
    (verify if a.check else create)(a.archive, catalog())
    print(checksum(a.archive), a.archive.name)


if __name__ == '__main__':
    main()
