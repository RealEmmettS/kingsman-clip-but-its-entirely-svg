#!/usr/bin/env python3
"""Measure the two painted doors and the panel below the window in drawing 09100."""
import argparse
import csv
import json
import subprocess as sp
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from package import GROUPS
from render import ROOT, FRAMES, digest
from surfaces import SIZES

INDEX = 9100
WIDTH, HEIGHT = 770, 322
BOXES = [(28, 9, 143, 261), (355, 15, 453, 238), (486, 106, 621, 181)]
LUMA = np.array([.2126, .7152, .0722])
SCALE = 'scale=770:322:flags=lanczos,format=rgb24'


def active_rgb(inputs, filters, source=None):
    args = ['ffmpeg', '-v', 'error', '-xerror', '-nostdin', '-filter_threads', '3', *inputs, '-an',
            '-vf', filters, '-frames:v', '1', '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1']
    pixels = sp.check_output(args, stdin=source)
    return np.frombuffer(pixels, np.uint8).reshape(HEIGHT, WIDTH, 3).astype('float64')


def decode(key):
    movie = GROUPS[key][0]
    size = '4k' if key == 'preview' else key.removeprefix('web-')
    w, h = SIZES[size] if key != 'preview' else (1920, 804)
    # A seek to the previous second is only an optimization. Keep original PTS and
    # require an exact 9100*1001 timestamp. An incorrect or missing frame fails the reshape.
    tick = INDEX*1001
    # Convert the limited-range YUV at its own size first, so all of the
    # comparisons use the same RGB resampling step as the raw SVG picture.
    rgb = ('scale=iw:ih:flags=bicubic+accurate_rnd+full_chroma_int:in_color_matrix=bt709:'
           'in_range=tv:out_range=full,format=rgb24,')
    return active_rgb(['-copyts', '-ss', str(tick//24000-1), '-threads', '3', '-i', str(movie)],
                      f'select=eq(pts\\,{tick}),crop={w}:{h}:0:(ih-oh)/2,'+rgb+SCALE)


def draw(key):
    w, h = SIZES[key]
    with tempfile.TemporaryDirectory() as folder:
        table = Path(folder)/'drawing.csv'
        command = [ROOT/'build/svg_worker', FRAMES, str(w//3840), str(INDEX), '1', '1', table]
        with sp.Popen(command, stdout=sp.PIPE) as worker:
            image = active_rgb(['-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{w}x{h}', '-i', '-'],
                               SCALE, worker.stdout)
            if worker.wait():
                raise RuntimeError('Unable to paint the drawing')
        with table.open() as f:
            record, = csv.DictReader(f)
    return image, record['bgra_sha256']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('example', type=Path, help='The supplied side-by-side JPEG, s24.jpg')
    parser.add_argument('--all', action='store_true', help='Also measure all eight finished movies')
    parser.add_argument('--output', type=Path)
    a = parser.parse_args()
    source = np.asarray(Image.open(a.example).convert('RGB'), dtype='float64')
    if source.shape != (HEIGHT, 2*WIDTH, 3):
        raise ValueError('Expected the full 1540 × 322 comparison')
    reference, earlier = source[:, :WIDTH], source[:, WIDTH:]
    mask = np.zeros((HEIGHT, WIDTH), dtype=bool)
    for x0, y0, x1, y1 in BOXES:
        mask[y0:y1, x0:x1] = True

    def measure(values):
        pixels = values[mask]
        return {
            'mean_luma': round(float((pixels@LUMA).mean()), 5),
            'mean_absolute_luma_error': round(float(np.abs((pixels-reference[mask])@LUMA).mean()), 5),
            'mean_absolute_channel_error': round(float(np.abs(pixels-reference[mask]).mean()), 5)
        }

    results = {
        'frame': INDEX, 'example_sha256': digest(a.example), 'svg_sha256': digest(FRAMES/'09100.svg'),
        'method': 'Left half of the supplied s24.jpg as the reference. Right half as the early test. '
                  'Each picture is measured at 770 by 322. Decoded movies are converted from limited BT.709 to RGB at full size before Lanczos resizing. '
                  'Mean absolute luma error uses 0.2126 R + 0.7152 G + 0.0722 B on RGB codes from 0 to 255. '
                  'The three rectangles exclude the right and bottom boundaries. These local measurements only describe the selected paint areas.',
        'boxes_xyxy': BOXES, 'pixels': int(mask.sum()), 'reference': measure(reference), 'early_test': measure(earlier),
        'uncompressed': {}
    }
    for key in ['4k', '8k', '16k']:
        image, sha = draw(key)
        results['uncompressed'][key] = {**measure(image), 'bgra_sha256': sha}
    if a.all:
        results['decoded'] = {k: measure(decode(k)) for k in
                              ['4k', '8k', '16k', '4k-portrait', '8k-portrait', 'web-4k', 'web-8k', 'preview']}
    report = json.dumps(results, indent=2)+'\n'
    print(report, end='')
    if a.output:
        a.output.write_text(report)


if __name__ == '__main__':
    main()
