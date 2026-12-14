#!/usr/bin/env python3
"""Animate visibility, fill and stroke on the real doorway paths, entirely inside one SVG."""
import csv
import hashlib
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from audit_svg import audit, NS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'docs/proof/09100-layers.svg'
DURATION = 18
STAGES = [
    (0, 2, 'The finished drawing', 'Frame 09100   /   06:19.546'),
    (2, 4.5, 'Outlines', 'Every line follows an actual fill boundary.'),
    (4.5, 5.6, 'Background', 'Zero paths visible. One solid rectangle.'),
    (5.6, 10, 'Light and shadow', '19 tone layers define the scene.'),
    (10, 13.8, 'Color', '18 translucent fills add color.'),
    (13.8, 15.5, 'Fine detail', 'Four correction layers refine the edges.'),
    (15.5, 18, 'The finished drawing', '41 paths   /   9,867 closed contours'),
]


def change(attribute, states):
    # Add an explicit end state so all browsers agree at the repeat boundary.
    seq = [*states, (DURATION, states[-1][1])]
    when = ';'.join(f'{t/DURATION:.8f}' for t, _ in seq)
    what = ';'.join(v for _, v in seq)
    return (f'<animate attributeName="{attribute}" dur="{DURATION}s" repeatCount="indefinite" '
            f'calcMode="discrete" keyTimes="{when}" values="{what}"/>')


def build(art):
    paths = re.findall(r'<path [^>]+/>', art)
    if len(paths) != 41:
        raise ValueError('Expected doorway drawing with 41 path layers')
    meta = ET.fromstring(art)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 1536 864" style="background:#12100f">',
        '<title>Free Bird · The 41 paths in frame 09100</title>',
        '<desc>The finished drawing becomes outlines and then a solid background. The original paths return in order, from the shadows to the highlight corrections. This 18-second demonstration loops.</desc>',
        '<rect width="1536" height="864" fill="#12100f"/>',
        '<g fill="#f5efe4" font-family="Helvetica Neue,Arial,sans-serif">',
        '<text x="42" y="68" font-family="Georgia,serif" font-size="55" font-style="italic" font-weight="bold" letter-spacing="-2">Free Bird</text>',
        '<rect x="320" y="30" width="1" height="42" fill="#9c907f"/>',
        '<text x="355" y="61" font-size="24" letter-spacing="2">Kingsman in SVG</text>',
        '<text x="1493" y="62" font-family="Menlo,monospace" font-size="24" text-anchor="end" fill="#f1c477">09100.svg</text>',
        '</g>',
        f'<g transform="translate(0 104) scale(.25 {643.2/2576:.14f})" fill-rule="evenodd">',
        re.search(r'<rect [^>]+/>',art)[0],
        '<g stroke="#f4c77d" stroke-opacity="0" stroke-width="2.1" stroke-linejoin="round">',
        change('stroke-opacity', [(0,'0'), (2,'1'), (4.5,'0')]),
    ]
    schedule = []
    for i, path in enumerate(paths):
        if i < 19:
            time = 5.6+4.1*i/19
        elif i < 37:
            time = 10+3.5*(i-19)/18
        else:
            time = 13.8+1.4*(i-37)/4
        schedule.append(time)
        opacity = meta[2+i].get('fill-opacity','1')
        parts.append(path[:-2]+'>'+
                     change('fill-opacity', [(0,opacity), (2,'0'), (4.5,opacity)])+
                     change('visibility', [(0,'visible'), (4.5,'hidden'), (time,'visible')])+
                     '</path>')
    parts.extend(['</g></g>', '<g fill="#f5efe4" font-family="Helvetica Neue,Arial,sans-serif">'])
    for start, end, title, subtitle in STAGES:
        states = ([(0,'hidden')] if start else [])+[(start,'visible')]
        if end < DURATION:
            states.append((end,'hidden'))
        parts.extend([
            '<g visibility="'+('hidden' if start else 'visible')+'">'+change('visibility',states),
            f'<text x="42" y="807" font-family="Georgia,serif" font-size="36">{title}</text>',
            f'<text x="1492" y="806" font-size="24" text-anchor="end" fill="#cec4b6">{subtitle}</text>',
            '</g>',
        ])
    parts.append('<rect x="42" y="838" width="1450" height="4" fill="#433a30"/>')
    for i,t in enumerate(schedule):
        parts.append(f'<rect x="{42+i*35.4:.2f}" y="837" width="32" height="6" fill="#f1c477">'+
                     change('visibility',[(0,'visible'),(4.5,'hidden'),(t,'visible')])+'</rect>')
    parts.append('</g></svg>')
    return '\n'.join(parts)+'\n'


def main():
    data = (ROOT/'media/Free Bird - SVG/Frames/09100.svg').read_bytes()
    with (ROOT/'checks/frame-index.csv').open() as f:
        base = list(csv.DictReader(f))[9100]
    if hashlib.sha256(data).hexdigest() != base['sha256'] or audit(data,9100)[:2] != (41,9867):
        raise ValueError('Incorrect frame')
    demo = build(data.decode('ascii'))
    original = ET.fromstring(data)
    root = ET.fromstring(demo)
    if [p.attrib for p in original.iter(NS+'path')] != [p.attrib for p in root.iter(NS+'path')]:
        raise ValueError('A path changed')
    tags = {NS+tag for tag in ('svg','title','desc','rect','g','text','path','animate')}
    if any(n.tag not in tags or any(k.endswith('href') for k in n.attrib) for n in root.iter()):
        raise ValueError('Unexpected content')
    OUT.write_text(demo)
    print('Verified the same 41 paths and their exact d, id, opacity and fill attributes.')


if __name__ == '__main__':
    main()
