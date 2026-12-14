#!/usr/bin/env python3
"""Repackage the offline player for the numbered delivery folders.

Build with scripts/offline.py first. The HTML contains only the player, its
styles and three SVG assets. Keep the MP4 files and proof tools beside it
in their original subfolders. No cloud API or credentials are needed.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from offline import MARKER, ROOT, DOCS, OUTPUT
from inspector import write


def destinations():
    result = {}
    for key in ('4k','8k','16k','4k-portrait','8k-portrait','preview'):
        info = json.loads((ROOT/'checks/release'/(key+'.json')).read_text())
        source = Path(info['file'])
        if not source.is_relative_to('media') or '..' in source.parts:
            raise ValueError('Unexpected movie path')
        result[source] = (Path('02 - Editable SVGs and audio/Free Bird - HD preview.mp4')
                          if key == 'preview' else Path('01 - Movies')/source.name)
    for name in ('Inspect SVG frames.html','Check the movies.html'):
        result[Path(name)] = Path('03 - Proof')/name
    return result


def svg_url(name):
    data = (DOCS/'assets'/name).read_bytes()
    if name == '02780.svg':
        if hashlib.sha256(data).digest() != hashlib.sha256(
                (ROOT/'media/Free Bird - SVG/Frames/02780.svg').read_bytes()).digest():
            raise ValueError('Cover differs from the drawing')
    return 'data:image/svg+xml;base64,' + base64.b64encode(data).decode('ascii')


def build():
    html = OUTPUT.read_text()
    if MARKER not in html:
        raise ValueError('Build the offline player first')
    for source, dest in destinations().items():
        old, new = quote(source.as_posix()), quote(dest.as_posix())
        if html.count('"'+old+'"') != 1:
            raise ValueError('Check relative path '+str(source))
        html = html.replace('"'+old+'"','"'+new+'"')
    html = html.replace('from media/Movies','from 01 - Movies')
    html = html.replace('<link rel="preload" href="docs/assets/02780.svg" as="image" type="image/svg+xml">','')
    html = html.replace('docs/assets/mark.svg', svg_url('mark.svg'))
    html = html.replace('docs/assets/02780.svg', svg_url('02780.svg'))
    css = (DOCS/'screen.css').read_text().replace('assets/matte.svg', svg_url('matte.svg'))
    if '</style' in css.lower():
        raise ValueError('Unexpected inline style')
    html = html.replace('<link rel="stylesheet" href="docs/screen.css">','<style>'+css+'</style>')
    if 'docs/assets/' in html or 'docs/screen.css' in html or html.count('data:image/svg+xml;base64,') != 3:
        raise ValueError('A player asset is missing')
    return html


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,default=ROOT/'work/folder-player'/OUTPUT.name)
    args=ap.parse_args()
    if args.output.resolve()==OUTPUT.resolve() or args.output.is_symlink():
        raise ValueError('Keep the folder edition separate from the project player')
    if args.output.exists() and MARKER not in args.output.read_text():
        raise FileExistsError(args.output)
    html = build()
    write(args.output,html)
    print(args.output.name, hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__=='__main__':
    main()
