#!/usr/bin/env python3
"""Render the saved SVGs with offline Chrome and compare them with the 4K master.

The browser gets only the drawings. Its full-size RGBA hashes are captured
before any downsampling. FFmpeg starts after the browser has closed. The
movie is lossy, so the comparison uses color averages, not equal hashes.
"""
import argparse
import base64
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / 'checks'
FRAMES = ROOT / 'media/Free Bird - SVG/Frames'
COUNT = 11023
BATCH = 64
W, H = 480, 201
SIZE = W * H * 3

DOCUMENT = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src blob:">
<input type="file" multiple accept=".svg"><canvas width="3840" height="1608"></canvas>"""

PAINT = r"""async ([slot, name, hash]) => {
  const file = document.querySelector('input').files[slot]
  if (file.name !== name) throw new Error('Wrong file ' + file.name)
  const sha = async data => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
    n => n.toString(16).padStart(2,'0')).join('')
  const bytes = await file.arrayBuffer()
  if (await sha(bytes) !== hash) throw new Error('Changed drawing ' + name)
  const url = URL.createObjectURL(new Blob([bytes], {type:'image/svg+xml'}))
  try {
    const img = new Image()
    img.src = url
    await img.decode()
    const ctx = document.querySelector('canvas').getContext('2d',{willReadFrequently:true})
    if (img.naturalWidth !== 3840 || img.naturalHeight !== 1608) throw new Error('Wrong size ' + name)
    ctx.clearRect(0,0,3840,1608)
    ctx.drawImage(img,0,0)
    const rgba = ctx.getImageData(0,0,3840,1608).data
    const digest = await sha(rgba)
    const rgb = new Uint8Array(480*201*3)
    let j = 0
    for (let y=0; y<1608; y+=8) {
      for (let x=0; x<3840; x+=8) {
        let r=0, g=0, b=0, a=0
        for (let v=0; v<8; ++v) {
          let p = ((y+v)*3840+x)*4
          for (let u=0; u<8; ++u,p+=4) {
            r+=rgba[p]; g+=rgba[p+1]; b+=rgba[p+2]; a+=rgba[p+3]
          }
        }
        if (a !== 64*255) throw new Error('Transparent pixel in ' + name)
        rgb[j++] = (r+32)>>6
        rgb[j++] = (g+32)>>6
        rgb[j++] = (b+32)>>6
      }
    }
    let data = ''
    for(let i=0; i<rgb.length; i+=16384) data+=String.fromCharCode(...rgb.subarray(i,i+16384))
    return [digest, btoa(data)]
  } finally { URL.revokeObjectURL(url) }
}"""


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def paint(index, frames, folder):
    address = folder / 'local.html'
    address.write_text(DOCUMENT)
    errors, requests, rows = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True, args=['--mute-audio'])
        try:
            version = browser.version
            context = browser.new_context(offline=True, service_workers='block')
            context.on('request', lambda req: requests.append(req.url)
                       if not req.url.startswith('blob:') and req.url != address.as_uri() else None)
            for start in range(0, len(index), BATCH):
                batch = index[start:start+BATCH]
                page = context.new_page()
                page.on('pageerror', lambda e: errors.append(str(e)))
                try:
                    page.goto(address.as_uri())
                    page.locator('input').set_input_files([frames / item['file'] for item in batch],
                                                          timeout=120000)
                    with (folder / f'{start:05d}.rgb').open('xb') as out:
                        for j, item in enumerate(batch):
                            digest, text = page.evaluate(PAINT, [j, item['file'], item['sha256']])
                            pixels = base64.b64decode(text, validate=True)
                            if len(pixels) != SIZE or requests or errors:
                                raise ValueError((item['file'], len(pixels), requests, errors))
                            out.write(pixels)
                            rows.append(dict(frame=start+j, svg_sha256=item['sha256'],
                                             chrome_rgba_sha256=digest))
                finally:
                    page.close()
                print('Chrome painted', len(rows), 'drawings', flush=True)
        finally:
            browser.close()
    if requests or errors or len(rows) != len(index):
        raise ValueError((len(rows), requests, errors))
    return version, rows


def compare(movie, folder, rows):
    # Decode the active picture first, then average each block in RGB space.
    filters = ('crop=3840:1608:0:276,scale=3840:1608:in_range=tv:in_color_matrix=bt709:'
               'flags=bicubic+accurate_rnd,format=gbrp,scale=480:201:flags=area,format=rgb24')
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-threads', '3', '-filter_threads', '2',
           '-i', movie, '-map', '0:v:0', '-an', '-vf', filters, '-fps_mode', 'passthrough',
           '-threads', '1', '-f', 'rawvideo']
    if len(rows) != COUNT:
        cmd.extend(['-frames:v', str(len(rows))])
    with subprocess.Popen(cmd + ['pipe:1'], stdout=subprocess.PIPE) as proc:
        try:
            for start in range(0, len(rows), BATCH):
                batch = rows[start:start+BATCH]
                art = np.fromfile(folder / f'{start:05d}.rgb', np.uint8).reshape(len(batch), SIZE)
                for j, row in enumerate(batch):
                    video = np.frombuffer(proc.stdout.read(SIZE), np.uint8)
                    if len(video) != SIZE:
                        raise ValueError('Short movie at ' + str(row['frame']))
                    delta = np.abs(art[j].astype(np.int16) - video)
                    row['rgb_mae'] = round(float(delta.mean()), 6)
                    row['rgb_mse'] = round(float(np.square(delta, dtype=np.int32).mean()), 6)
                    histogram = np.cumsum(np.bincount(delta))
                    row['p99_absolute_error'] = int(np.searchsorted(histogram, .99 * SIZE))
                    row['peak_absolute_error'] = int(delta.max())
                print('Compared', start+len(batch), 'frames', flush=True)
            if proc.stdout.read(1) or proc.wait():
                raise ValueError('Unexpected picture count or decoder error')
        finally:
            proc.stdout.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--library', type=Path, default=ROOT, help='Root containing the media directory')
    ap.add_argument('--limit', type=int, default=COUNT, help='Check a prefix for a quick test')
    ap.add_argument('--output', type=Path, default=ROOT / 'work/browser-art')
    args = ap.parse_args()
    if not 1 <= args.limit <= COUNT:
        ap.error('Invalid drawing count')
    with (CHECKS / 'frame-index.csv').open(newline='') as f:
        index = list(csv.DictReader(f))
    if [i['file'] for i in index] != [f'{i:05d}.svg' for i in range(COUNT)]:
        raise ValueError('Unexpected drawing order')
    library = args.library.resolve()
    frames = library / FRAMES.relative_to(ROOT)
    output = args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    movie_info = json.loads((CHECKS / 'movies/4k.json').read_text())
    with tempfile.TemporaryDirectory(dir=output) as td:
        temp = Path(td)
        version, rows = paint(index[:args.limit], frames, temp)
        movie = library / movie_info['file']
        if sha(movie) != movie_info['sha256']:
            raise ValueError('Unexpected 4K master')
        compare(movie, temp, rows)
    table = output / 'chrome.csv'
    with table.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    values = np.array([row['rgb_mae'] for row in rows])
    summary = dict(chrome=version, frames=len(rows), verified_svg_hashes=len(rows),
                   drawing_size=[3840, 1608], fully_opaque=len(rows), network_requests=0,
                   distinct_chrome_rgba_hashes=len({r['chrome_rgba_sha256'] for r in rows}),
                   movie_sha256=movie_info['sha256'], table_sha256=sha(table),
                   method='Each file decoded by offline Chrome at its intrinsic size. '
                          'RGB error on 480 by 201 block averages against the decoded 4K master. '
                          'Channel range 0 to 255. The browser was closed before movie decoding.',
                   mean_rgb_mae=round(float(values.mean()), 6),
                   max_rgb_mae=float(values.max()), max_rgb_mae_frame=int(values.argmax()),
                   pooled_psnr_db=round(float(10*np.log10(255**2/np.mean(
                       [r['rgb_mse'] for r in rows]))), 6))
    report = json.dumps(summary, indent=2, allow_nan=False) + '\n'
    (output / 'chrome.json').write_text(report)
    print(report, end='')


if __name__ == '__main__':
    main()
