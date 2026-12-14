#!/usr/bin/env python3
"""Package a shareable, video-free set of examples, measurements and verification code."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from check_rebuild import check, read_surfaces
from inspector import ROOT, FRAMES, SAMPLES

NAME = 'Free Bird - SVG Proof'
OFFLINE = ROOT/'Inspect SVG frames.html'


def entries():
    record = check(read_surfaces())
    assets = [
        'checks/rebuild/README.md', 'checks/rebuild/result.json', 'checks/rebuild/packets.csv',
        'checks/rebuild/chrome.json', 'checks/rebuild/chrome.csv', 'tests/browser_art.py',
        'requirements-review.txt',
        'checks/rebuild/xml.json', 'checks/rebuild/xml.csv', 'checks/rebuild/drawings.csv',
        'checks/rebuild/recipe.json', 'checks/movies/4k.json', 'checks/movies/8k.json',
        'checks/frame-index.csv', 'checks/proof.json', 'checks/surfaces.csv', 'checks/surfaces.json',
        'scripts/audit_svg.py', 'scripts/compare_packets.py', 'scripts/check_rebuild.py',
        'scripts/rebuild_video.py', 'scripts/surfaces.py', 'scripts/render.py', 'render/render_svg.cpp',
        'render/draw.py', 'media/Free Bird - SVG/Checks/integrity.csv'
    ]
    data = {p: (ROOT/p).read_bytes() for p in assets}
    data[OFFLINE.name] = OFFLINE.read_bytes()
    data['Check the movies.html'] = (ROOT/'Check the movies.html').read_bytes()
    data['09100-layers.svg'] = (ROOT/'docs/proof/09100-layers.svg').read_bytes()
    data['doorway-motion.svg'] = (ROOT/'docs/proof/doorway-motion.svg').read_bytes()
    with (ROOT/'checks/frame-index.csv').open(newline='') as f:
        index = list(csv.DictReader(f))
    for n in SAMPLES:
        file = FRAMES/f'{n:05d}.svg'
        raw = file.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=index[n]['sha256']:
            raise ValueError(file)
        data['Examples/'+file.name] = raw
    data['README.md'] = (f"""# Free Bird · SVG proof

This package contains six standalone drawings, a 24-frame motion sample, a layer animation, an offline inspector, the measurements for every frame and the code for checking them. It contains no video, audio or raster images.

1. Open **Inspect SVG frames.html** in a browser. Disconnect from the internet if you like. Switch to **Outlines**. Then choose **Hide paths** and drag the slider to the right. Only the flat background is present at zero.
2. Open **09100-layers.svg** in a browser for an 18-second demonstration without JavaScript. The paths are identical to those in **Examples/09100.svg**.
3. Open **doorway-motion.svg** in a browser to watch 24 consecutive drawings at quarter speed. Open the files in **Examples** in a text editor. Look for the rectangle, the path IDs, the fill colors and the path coordinates.
4. See **checks/rebuild/README.md** for the whole-film test. The isolated silent render matched {record['byte_identical_pictures']:,} of {record['pictures']:,} compressed H.264 pictures in the released 4K master. Audio and container bytes are outside that comparison.
5. If you have the MP4s, open **Check the movies.html**. Select the 4K landscape master and the silent 4K rebuild together for a direct picture comparison. One file at a time also works. The page reads local files without uploading them. The hashes and offsets are included in this ZIP.
6. See **checks/rebuild/chrome.csv** for the result of opening every drawing with Chrome offline. Chrome drew each SVG at 3840 × 1608. After Chrome closed, the test compared the colors with the same frame of the 4K movie.

The artwork was automatically rotoscoped from the original live-action reference. The soundtrack is the original audio from the supplied MP4. The clip itself is delivered as a compressed video.

For the complete inputs, visit [the project](https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg). The full-size SVG package has all 11,023 drawings. From the root of this smaller package, run the following after obtaining that Frames folder.

```sh
python3 scripts/audit_svg.py "/path/to/Frames" --index checks/frame-index.csv
python3 scripts/check_rebuild.py
```

The first command inspects the actual artwork. The second compares the included evidence tables. Use the full repository to restore and re-encode the film.
""").encode()
    data['SHA256SUMS'] = ''.join(f'{hashlib.sha256(data[k]).hexdigest()}  {k}\n' for k in sorted(data)).encode()
    return data


def verify(path, data):
    with ZipFile(path) as z:
        if z.namelist()!=[NAME+'/'+k for k in sorted(data)]:
            raise ValueError('Unexpected ZIP entries')
        for name, contents in data.items():
            if z.read(NAME+'/'+name)!=contents:
                raise ValueError('Changed entry '+name)
    print(json.dumps({'members':len(data),'bytes':path.stat().st_size,
                      'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('path',type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    data=entries()
    if args.check:
        verify(args.path,data)
        return
    partial=args.path.with_suffix('.partial')
    if args.path.exists() or args.path.is_symlink():
        raise FileExistsError(args.path)
    with ZipFile(partial,'x',compression=ZIP_DEFLATED,compresslevel=5) as z:
        for name in sorted(data):
            info=ZipInfo(NAME+'/'+name,date_time=(2026,12,14,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,data[name],compress_type=ZIP_DEFLATED,compresslevel=5)
    verify(partial,data)
    partial.rename(args.path)


if __name__=='__main__':
    main()
