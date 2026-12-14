#!/usr/bin/env python3
"""Build a silent H.264 movie from the SVG folder alone on macOS.

The two processes that produce the video cannot read files from the user's
home outside their temporary directory. The release MP4 is never an argument
to this program. Compare the saved result separately with compare_packets.py.
"""
import argparse
from pathlib import Path
import csv
import hashlib
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COUNT = 11023
FILTER = ('scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p,'
          'pad=3840:2160:0:276,setsar=1,setparams=range=tv:color_primaries=bt709:'
          'color_trc=bt709:colorspace=bt709')
PROFILE = r'''(version 1)
(allow default)
(deny network*)
(deny file-read-data (subpath (param "HOME_ROOT")))
(allow file-read-data (subpath (param "RUN_DIR")))
(deny file-read-data (regex #"\.(mp4|m4a|mov|mkv|webm|avi|m4v|mpeg|ts|jpg|jpeg|png|gif|webp|heic|tiff)$"))
'''


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--frames', type=Path, default=ROOT/'media/Free Bird - SVG/Frames')
    ap.add_argument('--workers', type=int, choices=range(1, 15), default=3)
    args = ap.parse_args()
    home = Path.home().resolve()
    frames = args.frames.resolve()
    if not Path('/usr/bin/sandbox-exec').is_file():
        raise SystemExit('This independent isolation test requires the macOS sandbox-exec utility.')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise SystemExit('FFmpeg required')
    (ROOT/'work').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=ROOT/'work', prefix='only-svg.')).resolve()
    print(out, flush=True)
    with (ROOT/'checks/frame-index.csv').open(newline='') as f:
        manifest = list(csv.DictReader(f))
    if len(manifest) != COUNT:
        raise ValueError('Incomplete index')
    # No links to the project directory, the reference movie or any audio.
    dest = out/'Frames'
    dest.mkdir()
    paths = []
    for i, info in enumerate(manifest):
        name = f'{i:05d}.svg'
        source = frames/name
        if info['file'] != name or not source.is_file() or source.is_symlink():
            raise ValueError('Expected regular drawings in order')
        paths.append(source)
    for i in range(0, COUNT, 100):
        sp.run(['/bin/cp', '-cn', *paths[i:i+100], dest], check=True)
    for item in manifest:
        copy = dest/item['file']
        if copy.is_symlink() or digest(copy) != item['sha256']:
            raise ValueError('Different drawing '+copy.name)
    for name in ('render_svg.cpp', 'draw.py'):
        shutil.copyfile(ROOT/'render'/name, out/name)
    sp.run(['clang++', '-std=c++20', '-O3', '-ffast-math', '-mcpu=native',
            '-Wno-deprecated-declarations', '-framework', 'CoreGraphics', '-framework',
            'CoreFoundation', 'render_svg.cpp', '-o', 'svg_worker'], cwd=out, check=True)
    (out/'policy.sb').write_text(PROFILE)
    env = {'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'HOME': str(out), 'TMPDIR': str(out)}
    sandbox = ['/usr/bin/sandbox-exec', '-D', 'HOME_ROOT='+str(home), '-D', 'RUN_DIR='+str(out),
               '-f', 'policy.sb']
    # A negative control uses dummy bytes. A positive control reads a real SVG.
    canary = out/'unreadable.mp4'
    canary.write_bytes(b'not film data')
    for test in [canary, ROOT/'README.md'] if ROOT.is_relative_to(home) else [canary]:
        denied = sp.run(sandbox+['/bin/cat', test], cwd=out, env=env, capture_output=True)
        if not denied.returncode or denied.stdout or b'Operation not permitted' not in denied.stderr:
            raise RuntimeError(f'Unexpected sandbox control result for {test.name}')
    canary.unlink()
    sp.run(sandbox+['/bin/cat', 'Frames/09100.svg'], cwd=out, env=env, stdout=sp.DEVNULL, check=True)
    if set(x.name for x in out.iterdir()) != {'Frames', 'policy.sb', 'draw.py', 'render_svg.cpp', 'svg_worker'}:
        raise ValueError('Unexpected working file')
    draw = [sys.executable, '-IB', 'draw.py', 'Frames', '1', '0', str(COUNT), str(args.workers), 'drawings.csv']
    # The only FFmpeg input is the pipe of uncompressed BGRA pictures.
    encode = [ffmpeg, '-v', 'error', '-nostdin', '-xerror', '-f', 'rawvideo', '-video_size',
              '3840x1608', '-pixel_format', 'bgra', '-framerate', '24000/1001', '-i', 'pipe:0',
              '-map', '0:v:0', '-an', '-vf', FILTER, '-filter_threads', '3',
              '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'veryfast', '-crf', '13',
              '-threads', '6', '-color_primaries', 'bt709', '-color_trc', 'bt709',
              '-colorspace', 'bt709', '-color_range', 'tv', '-g', '72', '-fps_mode', 'passthrough',
              '-video_track_timescale', '24000', '-movflags', '+write_colr', '-f', 'mp4', 'silent.partial']
    print('Checked all input hashes and sandbox controls. Encoding from one raw pipe.', flush=True)
    with sp.Popen(sandbox+draw, cwd=out, env=env, stdout=sp.PIPE) as worker:
        try:
            run = sp.run(sandbox+encode, cwd=out, env=env, stdin=worker.stdout)
        finally:
            worker.stdout.close()
        if worker.wait() or run.returncode:
            raise RuntimeError('Isolated rendering or encoding failed')
    with (out/'drawings.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != COUNT or any(int(row['frame']) != i or row['sha256'] != manifest[i]['sha256']
                                 for i, row in enumerate(rows)):
        raise ValueError('Unexpected source hash or rendering order')
    (out/'silent.partial').rename(out/'silent.mp4')
    receipt = {
        'input': 'One 3840 x 1608 BGRA pipe from the paths in 00000.svg through 11022.svg',
        'frames': COUNT, 'movie_inputs': 0, 'audio_inputs': 0,
        'sandbox': PROFILE, 'denied_mp4_control': True, 'allowed_svg_control': True,
        'denied_home_project_read_control': ROOT.is_relative_to(home),
        'render_svg_cpp_sha256': digest(out/'render_svg.cpp'),
        'driver_sha256': digest(out/'draw.py'), 'drawing_table_sha256': digest(out/'drawings.csv'),
        'silent_mp4_sha256': digest(out/'silent.mp4'),
        'ffmpeg': sp.check_output([ffmpeg, '-version'], text=True).splitlines()[0],
        'encoding_arguments': encode[1:],
    }
    (out/'recipe.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print('Finished', out/'silent.mp4', flush=True)


if __name__ == '__main__':
    main()
