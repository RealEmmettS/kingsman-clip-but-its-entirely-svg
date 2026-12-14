#!/usr/bin/env python3
"""Check the timing and content of every AAC packet against the reference tracks."""
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess as sp

from render import ROOT, PROJECT, digest

REPORT = ROOT/'checks/sound.json'


def fingerprint(file):
    data = json.loads(sp.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries',
        'packet=stream_index,pts,dts,duration,size,data_hash:stream=index,channels,codec_name,time_base,extradata_hash',
        '-show_data_hash', 'sha256', '-of', 'json', file]))
    packets = defaultdict(list)
    for item in data['packets']:
        packets[item['stream_index']].append(item)
    result = {}
    for stream in data['streams']:
        key = str(stream['channels'])
        if key in result or stream['codec_name'] != 'aac':
            raise ValueError('Unexpected audio layout in '+str(file))
        entries = packets[stream['index']]
        if not entries:
            raise ValueError('Missing AAC packets')
        h = hashlib.sha256()
        position = 0
        for row in entries:
            if row['pts'] != position or row['dts'] != position or row['duration'] != 1024:
                raise ValueError(f'Audio discontinuity at sample {position} in {file}')
            h.update(struct.pack('>qqII', row['pts'], row['dts'], row['duration'], int(row['size'])))
            h.update(bytes.fromhex(row['data_hash'].split(':')[1]))
            position += row['duration']
        result[key] = {
            'packets': len(entries), 'time_base': stream['time_base'], 'duration_samples': position,
            'decoder_config_sha256': stream['extradata_hash'].split(':')[1], 'timed_packets_sha256': h.hexdigest()
        }
    return result


def verify(file, channels):
    expected = json.loads(REPORT.read_text())
    if expected['reference_sha256'] != (ROOT/'checks/reference.sha256').read_text().strip():
        raise ValueError('Unexpected audio reference')
    actual = fingerprint(file)
    if actual != {str(n): expected['tracks'][str(n)] for n in channels}:
        raise ValueError('AAC configuration, timing or packet data changed in '+str(file))
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, help='Build the record from the original assembled MP4')
    args = parser.parse_args()
    if args.reference is not None:
        sha = digest(args.reference)
        if sha != (ROOT/'checks/reference.sha256').read_text().strip():
            raise ValueError('Incorrect reference movie')
        tracks = fingerprint(args.reference)
        if set(tracks) != {'2', '6'}:
            raise ValueError('Wrong audio layout in the reference')
        record = {
            'reference_sha256': sha,
            'method': 'For each track, concatenate big-endian signed 64-bit PTS and DTS, unsigned 32-bit duration and size, '
                      'and the 32-byte SHA-256 of each AAC packet in sequence. Hash this sequence with SHA-256.',
            'tracks': tracks
        }
        REPORT.write_text(json.dumps(record, indent=2)+'\n')
    for filename, channels in [('Stereo.m4a', 2), ('Surround.m4a', 6)]:
        print(filename, verify(PROJECT/filename, [channels]))


if __name__ == '__main__':
    main()
