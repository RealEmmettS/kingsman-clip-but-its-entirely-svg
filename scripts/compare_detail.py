#!/usr/bin/env python3
"""Measure local and global differences between a high-resolution master and the 4K drawings."""
import argparse
import csv
import time
from pathlib import Path
import subprocess as sp

import numpy as np
from render import N, ROOT

W, H = 1536, 644
MOVIES = ROOT / 'media/Movies'


def master(size):
    return MOVIES / f'Kingsman - Free Bird - Rotoscope {size}K.mp4'


def command(size, movie, count, hardware):
    factor = size//4
    crop = f'crop={3840*factor}:{1608*factor}:0:{276*factor}'
    args = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-threads', '6' if size == 16 else '2',
            '-filter_threads', str(factor)]
    if size <= 8 and hardware:
        args += ['-hwaccel', 'videotoolbox']
    return args + ['-i', movie, '-map', '0:v:0', '-an', '-vf',
                   f'{crop},scale={W}:{H}:flags=area,format=yuv420p,extractplanes=y',
                   '-frames:v', str(count), '-fps_mode', 'passthrough', '-threads', '1',
                   '-f', 'rawvideo', 'pipe:1']


def stats(a, b):
    """Luma differences on the same grid, in 8-bit limited-range code values."""
    diff = np.abs(a.astype(np.int16) - b)
    hist = np.bincount(diff.ravel(), minlength=256)
    # Full 4x4 blocks cover the grid. The 8x8 test omits the last 4 rows.
    small = diff.reshape(H//4, 4, W//4, 4).sum((1, 3), dtype=np.int32)
    y, x = divmod(small.argmax(), W//4)
    large = small[:-1, :].reshape(H//8, 2, W//8, 2).sum((1, 3))
    return dict(mean=round(diff.mean(), 6), mse=round(np.square(diff, dtype=np.int32).mean(), 6),
                peak=int(diff.max()), b4=small.max()/16, b8=large.max()/64, x=x*4, y=y*4,
                over10=hist[11:].sum(), over20=hist[21:].sum(), over32=hist[33:].sum(),
                over60=hist[61:].sum(), over100=hist[101:].sum())


def compare(source, reference, output, hardware, size=16):
    block = W*H
    output.parent.mkdir(exist_ok=True, parents=True)
    with (sp.Popen(command(size, source, N, hardware), stdout=sp.PIPE) as video,
          sp.Popen(command(4, reference, N, hardware), stdout=sp.PIPE) as ref,
          output.open('x', newline='') as f):
        try:
            for i in range(N):
                a = np.frombuffer(video.stdout.read(block), np.uint8).reshape(H, W)
                b = np.frombuffer(ref.stdout.read(block), np.uint8).reshape(H, W)
                row = stats(a, b)
                if not i:
                    out = csv.DictWriter(f, fieldnames=['frame', *row.keys()], lineterminator='\n')
                    out.writeheader()
                out.writerow(dict(frame=i, **row))
                if i % 100 == 0 or row['over60'] or row['b4'] > 16:
                    print(time.strftime('%T'), i, row['mean'], row['b4'], row['over20'], row['over60'], flush=True)
                    f.flush()
            if video.wait() or ref.wait():
                raise RuntimeError('Decoder failed')
        finally:
            video.stdout.close()
            ref.stdout.close()
    print('Compared', N, 'frames')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output', type=Path, help='New CSV file for the comparison')
    ap.add_argument('--size', type=int, choices=[8, 16], default=16)
    ap.add_argument('--movie', type=Path, help='Default is the released master at the selected resolution')
    ap.add_argument('--reference', type=Path, default=master(4))
    ap.add_argument('--hardware', action='store_true', help='Use VideoToolbox for 4K and 8K only')
    args = ap.parse_args()
    compare(args.movie or master(args.size), args.reference, args.output, args.hardware, args.size)
