#!/usr/bin/env python3
"""Independently audit Free Bird frame files using Python's standard XML parser.

Run with Python 3.11+. No renderer, FFmpeg, media, repository imports or network
are needed. Give the path to the Frames directory. Optionally add --index with
the published frame-index.csv to check every digest, position and path count.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

NS = '{http://www.w3.org/2000/svg}'
COUNT = 11023
COLOR = re.compile('#[0-9a-f]{6}')
IDENTIFIER = re.compile(r'(?:tone|tint|refine|restore|fine)-[a-z0-9-]+')
OPACITY = re.compile(r'0\.\d{3}')
CANVAS = {'width': '3840', 'height': '1608', 'viewBox': '0 0 6144 2576',
          'preserveAspectRatio': 'none', 'fill-rule': 'evenodd'}


def audit(source, number):
    # Refuse DTDs, entity references, comments, processing instructions and
    # any element or attribute outside the exact drawing subset.
    if not source.isascii() or b'<!' in source or b'<?' in source or b'&' in source:
        raise ValueError('Unexpected markup or encoding')
    root = ET.fromstring(source)
    if root.tag != NS+'svg' or root.attrib != CANVAS or len(root) < 3 or root.text:
        raise ValueError('Unexpected canvas')
    title, rect = root[:2]
    if (title.tag != NS+'title' or title.attrib or title.text != f'Free Bird / {number:05d}'
            or rect.tag != NS+'rect' or not COLOR.fullmatch(rect.get('fill', ''))
            or rect.attrib != {'width': '6144', 'height': '2576', 'fill': rect.get('fill')}):
        raise ValueError('Unexpected title or background')
    ids = set()
    rings = 0
    for child in root:
        if len(child) or child.tail or (child is not title and child.text):
            raise ValueError('Unexpected content')
    for p in root[2:]:
        if p.tag != NS+'path' or set(p.attrib)-{'id', 'fill', 'fill-opacity', 'd'}:
            raise ValueError('Non-path layer or unexpected attribute')
        name = p.get('id', '')
        if name in ids or not IDENTIFIER.fullmatch(name) or not COLOR.fullmatch(p.get('fill', '')):
            raise ValueError('Invalid path ID or non-solid fill')
        if 'fill-opacity' in p.attrib and not OPACITY.fullmatch(p.get('fill-opacity')):
            raise ValueError('Invalid opacity')
        d = p.get('d', '').encode('ascii')
        if not d.startswith(b'M') or not d.endswith(b'Z') or d.translate(None, b'MlqZ- 0123456789'):
            raise ValueError('Unexpected path data')
        moves = d.count(b'M')
        if moves != d.count(b'Z'):
            raise ValueError('Missing close command')
        rings += moves
        ids.add(name)
    # Hash the background and geometry without the changing frame title.
    body = memoryview(source)[source.index(b'</title>')+8:]
    return len(ids), rings, hashlib.sha256(body).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('frames', type=Path, help='Folder containing 00000.svg through 11022.svg')
    ap.add_argument('--index', type=Path, help='Also verify the published frame index')
    ap.add_argument('--summary', type=Path, help='Write the JSON summary')
    ap.add_argument('--table', type=Path, help='Write the individual frame results as CSV')
    args = ap.parse_args()
    if not args.frames.is_dir():
        raise FileNotFoundError(args.frames)
    expected = [f'{n:05d}.svg' for n in range(COUNT)]
    if sorted(p.name for p in args.frames.iterdir() if p.suffix.lower()=='.svg') != expected:
        raise ValueError('The directory does not contain the exact sequence 00000.svg to 11022.svg')
    if args.index:
        with args.index.open(newline='') as f:
            index = list(csv.DictReader(f))
        if [row['file'] for row in index] != expected:
            raise ValueError('Incorrect frame order in index')
    rows = []
    unique = set()
    sequence = hashlib.sha256()
    for n, name in enumerate(expected):
        path = args.frames/name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Expected regular file '+name)
        source = path.read_bytes()
        sha = hashlib.sha256(source).hexdigest()
        try:
            paths, contours, artwork = audit(source, n)
        except (ValueError, ET.ParseError) as error:
            raise ValueError(f'{name} failed the SVG-only test. {error}') from error
        if args.index:
            row = index[n]
            if (int(row['pts_24000']), int(row['bytes']), row['sha256'], int(row['paths']), int(row['contours'])) != (
                    n*1001, len(source), sha, paths, contours):
                raise ValueError('Does not match the published index at '+name)
        unique.add(artwork)
        sequence.update(bytes.fromhex(sha))
        rows.append((name, n*1001, len(source), paths, contours, sha, artwork))
        if n % 500 == 0:
            print('Read', name, file=sys.stderr, flush=True)
    result = {
        'files': len(rows), 'first': rows[0][0], 'last': rows[-1][0],
        'verified_against_frame_index': bool(args.index),
        'svg_bytes': sum(r[2] for r in rows),
        'allowed_elements': ['svg', 'title', 'rect', 'path'],
        'background_rectangles': COUNT, 'filled_paths': sum(r[3] for r in rows),
        'paired_move_and_close_commands': sum(r[4] for r in rows),
        'other_elements': 0, 'image_video_script_or_external_resource_elements': 0,
        'distinct_drawings_without_frame_titles': len(unique),
        'adjacent_equal_drawings': sum(a[-1]==b[-1] for a, b in zip(rows, rows[1:])),
        'sha256_of_concatenated_binary_file_digests_in_frame_order': sequence.hexdigest(),
        'scope': 'Reads SVG XML and solid fills only. The separate redraw test checks geometric endpoints and the movie.'
    }
    if args.table:
        with args.table.open('w', newline='') as f:
            out = csv.writer(f, lineterminator='\n')
            out.writerow(['file', 'pts_24000', 'bytes', 'paths', 'paired_contours', 'file_sha256', 'art_without_title_sha256'])
            out.writerows(rows)
    text = json.dumps(result, indent=2)
    if args.summary:
        args.summary.write_text(text+'\n')
    print(text)


if __name__ == '__main__':
    main()
