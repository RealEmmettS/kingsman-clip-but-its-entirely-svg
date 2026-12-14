#!/usr/bin/env python3
"""Repaint the few 8K groups that had the largest measured compression errors."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from render import ROOT, BINARY, PROJECT, FRAMES, N, digest, audit, verify_video

# Start and exclusive end frames, target and maximum kbit/s. Every boundary is
# a 72-frame closed IDR boundary in the first encode. No frame interpolation.
GROUPS = [(0, 144, 81000, 135000), (144, 216, 54000, 98000),
          (2592, 2736, 118000, 192000), (4536, 4752, 176000, 220000),
          (8784, 8856, 59000, 104000)]
FILTER = ('scale=out_color_matrix=bt709:out_range=tv:flags=bicubic,format=yuv420p10le,'
          'pad=7680:4320:0:552,setsar=1,format=p010le,setparams=range=tv:'
          'color_primaries=bt709:color_trc=bt709:colorspace=bt709')
FF = ['ffmpeg', '-v', 'error', '-nostdin', '-xerror', '-y']
COLOR = ['-tag:v', 'hvc1', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv']
CLOCK = ['-video_track_timescale', '24000', '-movflags', '+write_colr+faststart']


def note(*args):
    print(time.strftime('%H:%M:%S'), *args, flush=True)


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def inspect(path, count, headers=None):
    verify_video(path, 2, count)
    cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_data_hash', 'sha256',
           '-show_entries', 'stream=has_b_frames,extradata_hash,codec_tag_string:packet=pts,dts,flags,pos,size',
           '-of', 'json', path]
    dump = json.loads(sp.check_output(cmd))
    stream = dump['streams'][0]
    header = stream['extradata_hash']
    if (headers and header != headers) or stream['has_b_frames'] or stream['codec_tag_string'] != 'hvc1':
        raise ValueError('Video parameters differ at '+str(path))
    packets = dump['packets']
    if len(packets) != count:
        raise ValueError('Incorrect packet count')
    with path.open('rb') as data:
        for i, packet in enumerate(packets):
            if packet['pts'] != i*1001 or packet['dts'] != i*1001:
                raise ValueError(f'Unexpected presentation order at {i}')
            if i % 72 == 0:
                # Check the actual HEVC packet for IDR_W_RADL or IDR_N_LP.
                data.seek(int(packet['pos']))
                sample = data.read(int(packet['size']))
                offset = 0
                types = []
                while offset+4 < len(sample):
                    types.append((sample[offset+4] >> 1) & 63)
                    offset += 4+int.from_bytes(sample[offset:offset+4], 'big')
                if offset != len(sample) or 'K' not in packet['flags'] or not {19, 20}.intersection(types):
                    raise ValueError(f'No independent IDR picture at frame {i} in {path}')
    return header, packets


def copy_range(source, start, count, output):
    # All ranges are integral multiples of 3.003 seconds, except the film tail.
    if start % 72:
        raise ValueError('Unaligned start')
    sp.run(FF+['-ss', f'{start*1001/24000:.6f}', '-i', source, '-map', '0:v:0',
               '-frames:v', str(count), '-map_chapters', '-1', '-map_metadata', '-1',
               '-c:v', 'copy', *COLOR, *CLOCK, output], check=True)


def repaint(work, spec, manifest, original, header):
    start, end, rate, cap = spec
    count = end-start
    if start % 72 or end % 72 or count <= 0 or end > N:
        raise ValueError(spec)
    folder = work/f'{start:05d}-{end:05d}-{rate}-{cap}'
    folder.mkdir(exist_ok=True, parents=True)
    table = folder/'drawings.csv'
    movie = folder/'video.mp4'
    stamp = folder/'checked.json'
    raw = folder/'with-leader.mp4'
    if not stamp.exists():
        note('Drawing', start, 'to', end-1, rate, 'kb/s')
        draw = [BINARY, FRAMES, '2', str(start), str(count), '2', table]
        # A 72-frame warm-up lets the encoder settle before the first retained IDR.
        # For these two cuts a four-drawing loop better represents motion at the start.
        warmup = ('loop=loop=18:size=4:start=0,settb=expr=1001/24000,setpts=N'
                  if start in (2592, 8784) else 'tpad=start_mode=clone:start=72')
        # The leader is discarded at the following IDR. Nothing is added to the timeline.
        cmd = FF+['-filter_threads', '2', '-f', 'rawvideo', '-video_size', '7680x3216',
                  '-pixel_format', 'bgra', '-framerate', '24000/1001', '-i', 'pipe:0', '-an',
                  '-vf', FILTER+','+warmup,
                  '-c:v', 'hevc_videotoolbox', '-profile:v', 'main10', '-pix_fmt', 'p010le',
                  '-b:v', f'{rate}k', '-maxrate', f'{cap}k', '-bufsize', '240000k', '-g', '72',
                  *COLOR, '-fps_mode', 'passthrough', *CLOCK, raw]
        with (folder/'draw.log').open('w') as log, sp.Popen(draw, stdout=sp.PIPE, stderr=log) as p:
            try:
                result = sp.run(cmd, stdin=p.stdout)
            finally:
                p.stdout.close()
            if p.wait() or result.returncode:
                raise RuntimeError('8K draw or encode failed')
        inspect(raw, count+72, header)
        copy_range(raw, 72, count, movie)
    audit(table, start, count, manifest)
    if rows(table) != original[start:end]:
        raise ValueError('Pre-encode drawing differs at '+str(start))
    _, samples = inspect(movie, count, header)
    _, untrimmed = inspect(raw, count+72, header)
    if list(payloads(raw, untrimmed[72:])) != list(payloads(movie, samples)):
        raise ValueError('Incorrect frame range in replacement')
    result = {'start': start, 'end': end, 'rate_kbps': rate, 'maximum_kbps': cap,
              'drawing_sha256': digest(table), 'sha256': digest(movie), 'bytes': movie.stat().st_size}
    if stamp.exists():
        if result != json.loads(stamp.read_text()):
            raise ValueError('Cached section has changed')
    else:
        tmp = stamp.with_suffix('.tmp')
        tmp.write_text(json.dumps(result, indent=2)+'\n')
        tmp.replace(stamp)
    note('Checked', start, 'through', end-1, result['bytes'], 'bytes')
    return movie, samples, result


def payloads(path, packets):
    with path.open('rb') as f:
        for pkt in packets:
            f.seek(int(pkt['pos']))
            data = f.read(int(pkt['size']))
            if len(data) != int(pkt['size']):
                raise ValueError('Truncated packet')
            yield hashlib.sha256(data).hexdigest()


def collect_drawings(selections, destination):
    """Preserve the original bytes of each sparse audit under a common CSV header."""
    combined = bytearray()
    columns = None
    for start, end, _, _ in GROUPS:
        part, _, report = selections[start]
        data = (part.parent/'drawings.csv').read_bytes()
        if hashlib.sha256(data).hexdigest() != report['drawing_sha256']:
            raise ValueError(f'Changed drawing audit at {start}')
        fields, separator, body = data.partition(b'\n')
        if not separator or not body.endswith(b'\n') or body.count(b'\n') != end-start:
            raise ValueError(f'Invalid drawing audit at {start}')
        if columns is None:
            columns = fields
            combined.extend(fields+separator)
        elif fields != columns:
            raise ValueError(f'Inconsistent drawing columns at {start}')
        combined.extend(body)
    tmp = destination.with_suffix('.tmp')
    tmp.write_bytes(combined)
    tmp.replace(destination)
    return digest(destination)


def assemble(args, header, packets, selections):
    work = args.work_dir
    out = args.output
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    # Check every compressed video packet before and after muxing. All pictures
    # outside the chosen groups must be byte-identical to the first encode.
    original = list(payloads(args.base, packets))
    expected = original.copy()
    segments = []
    details = []
    cursor = 0
    def keep(first, end):
        if first == end:
            return
        part = work/f'keep-{first:05d}-{end:05d}.mp4'
        copy_range(args.base, first, end-first, part)
        _, samples = inspect(part, end-first, header)
        if list(payloads(part, samples)) != original[first:end]:
            raise ValueError('Inexact stream copy at '+str(first))
        segments.append((part, end-first))

    for start, end, _, _ in GROUPS:
        if start < cursor:
            raise ValueError('Overlapping replacement')
        keep(cursor, start)
        part, samples, report = selections[start]
        expected[start:end] = list(payloads(part, samples))
        details.append(report)
        segments.append((part, end-start))
        cursor = end
    keep(cursor, N)
    listing = work/'segments.ffconcat'
    listing.write_text('ffconcat version 1.0\n'+''.join(
        f'file {path.relative_to(work).as_posix()}\nduration {count*1001/24000:.9f}\n'
        for path, count in segments))
    pic_bytes = sum(p.stat().st_size for p, _ in segments)
    note('Video segments total', pic_bytes, 'bytes')
    ready = work/'ready.mp4'
    cmd = FF+['-f', 'concat', '-safe', '1', '-i', listing, '-i', PROJECT/'Stereo.m4a',
              '-i', PROJECT/'Surround.m4a', '-f', 'ffmetadata', '-i', ROOT/'render/chapters.ffmeta',
              '-map', '0:v:0', '-map', '1:a:0', '-map', '2:a:0', '-map_chapters', '3', '-c', 'copy', *COLOR,
              '-metadata', 'title=Free Bird · Kingsman in SVG · 8K',
              '-metadata', 'comment=Rendered from 11,023 standalone SVG drawings.',
              '-metadata:s:a:0', 'language=eng', '-metadata:s:a:1', 'language=eng',
              '-metadata:s:a:0', 'handler_name=English Stereo', '-metadata:s:a:1', 'handler_name=English 5.1',
              '-disposition:a:0', 'default', '-disposition:a:1', '0', *CLOCK, ready]
    sp.run(cmd, check=True)
    _, final = inspect(ready, N, header)
    actual = list(payloads(ready, final))
    if actual != expected:
        raise ValueError('Mux changed video packets')
    repainted = sum(g['end']-g['start'] for g in details)
    review = {
        'first_encode_sha256': digest(args.base), 'web_sha256': digest(ready),
        'hevc_configuration': header, 'frames': N,
        'redraw_csv_sha256': collect_drawings(selections, work/'replacements.csv'),
        'redrawn_frames_matching_initial_surfaces': repainted,
        'untouched_video_packets': N-repainted, 'matching_muxed_packets': len(actual),
        'ranges': 'Zero-based frame numbers. Start is inclusive and end is exclusive.',
        'replacements': details,
    }
    (work/'sections.json').write_text(json.dumps(review, indent=2)+'\n')
    if ready.stat().st_size >= 2**31:
        raise ValueError(f'{ready.stat().st_size} bytes exceeds the single-file limit')
    out.parent.mkdir(exist_ok=True, parents=True)
    ready.rename(out)
    note('Complete', out.name, out.stat().st_size, 'bytes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=ROOT/'work/web-8k/base.mp4')
    parser.add_argument('--table', type=Path, default=ROOT/'work/web-8k/web.csv')
    parser.add_argument('--work-dir', type=Path, default=ROOT/'work/web-8k/refine')
    parser.add_argument('--output', type=Path, default=ROOT/'media/Web/Free Bird - 8K.mp4')
    parser.add_argument('--only', type=int, choices=[g[0] for g in GROUPS])
    args = parser.parse_args()
    if not BINARY.exists():
        sp.run(['bash', ROOT/'render/build.sh'], check=True)
    manifest = rows(PROJECT/'Checks/integrity.csv')
    audit(args.table, 0, N, manifest)
    original = rows(args.table)
    header, packets = inspect(args.base, N)
    selections = {}
    for spec in GROUPS:
        if args.only is not None and args.only != spec[0]:
            continue
        selections[spec[0]] = repaint(args.work_dir, spec, manifest, original, header)
    if args.only is None:
        assemble(args, header, packets, selections)


if __name__ == '__main__':
    main()
