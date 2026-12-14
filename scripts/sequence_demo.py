#!/usr/bin/env python3
"""Play 24 consecutive doorway drawings as a self-contained SVG at quarter speed."""
import csv
import hashlib
from xml.etree import ElementTree as ET
from audit_svg import audit, NS
from inspector import ROOT, SITE, FRAMES, write

START, COUNT = 9088, 24
OUTPUT = SITE/'doorway-motion.svg'


def visibility(i):
    states = [(0, 'inline' if i==0 else 'none')]
    if i>0:
        states.append((i, 'inline'))
    if i<COUNT-1:
        states.append((i+1, 'none'))
    states.append((COUNT, 'none'))
    times = ';'.join(f'{k/COUNT:.10f}' for k, _ in states)
    values = ';'.join(v for _, v in states)
    return (f'<animate attributeName="display" dur="4.004s" repeatCount="indefinite" '
            f'calcMode="discrete" keyTimes="{times}" values="{values}"/>')


def main():
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 1536 864" style="background:#12100f">',
        '<title>Free Bird · 24 consecutive drawings</title>',
        '<desc>Frames 09088 to 09111. The loop lasts 4.004 seconds, four times the duration of these pictures in the film. It contains only vector geometry, text and timing elements.</desc>',
        '<rect width="1536" height="864" fill="#12100f"/>',
        '<g fill="#f5efe4" font-family="Helvetica Neue,Arial,sans-serif">',
        '<text x="42" y="68" font-family="Georgia,serif" font-size="55" font-style="italic" font-weight="bold" letter-spacing="-2">Free Bird</text>',
        '<rect x="320" y="30" width="1" height="42" fill="#9c907f"/>',
        '<text x="355" y="61" font-size="24" letter-spacing="2">Kingsman in SVG</text>',
        '<text x="42" y="807" font-family="Georgia,serif" font-size="36">24 consecutive drawings</text>',
        '<text x="1492" y="806" font-size="24" text-anchor="end" fill="#cec4b6">Quarter speed</text>',
        '<rect x="42" y="838" width="1450" height="4" fill="#433a30"/>',
        '</g>',
    ]
    with (ROOT/'checks/frame-index.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    originals = []
    for i in range(COUNT):
        n = START+i
        file = f'{n:05d}.svg'
        data = (FRAMES/file).read_bytes()
        if hashlib.sha256(data).hexdigest()!=rows[n]['sha256']:
            raise ValueError(file)
        audit(data,n)
        contents = data.decode('ascii').split('</title>',1)[1].removesuffix('</svg>')
        # Only the IDs change to keep every layer unique inside this shared document.
        contents = contents.replace('<path id="', f'<path id="f{n:05d}-')
        if contents.replace(f'id="f{n:05d}-', 'id="')!=data.decode('ascii').split('</title>',1)[1][:-6]:
            raise ValueError('Unexpected change in '+file)
        originals.append(data)
        parts.extend([
            f'<g id="frame-{n:05d}" display="{"inline" if not i else "none"}">',
            visibility(i),
            f'<text x="1493" y="62" font-family="Menlo,monospace" font-size="24" text-anchor="end" fill="#f1c477">{file}</text>',
            f'<g transform="translate(0 104) scale(.25 {643.2/2576:.14f})" fill-rule="evenodd">',
            contents, '</g>',
            f'<rect x="{42+i*60.41666667:.4f}" y="836" width="60" height="8" fill="#f1c477"/>',
            '</g>'
        ])
    result = '\n'.join([*parts, '</svg>'])+'\n'
    root = ET.fromstring(result)
    allowed = {NS+t for t in ['svg','title','desc','rect','g','text','path','animate']}
    if any(e.tag not in allowed or any(k.endswith('href') for k in e.attrib) for e in root.iter()):
        raise ValueError('Unexpected content')
    ids = [e.get('id') for e in root.iter() if 'id' in e.attrib]
    if len(ids)!=len(set(ids)):
        raise ValueError('Duplicate id')
    groups = [e for e in root if e.get('id','').startswith('frame-')]
    for i,(drawing,group) in enumerate(zip(originals,groups,strict=True)):
        source = ET.fromstring(drawing)
        art = group.find(NS+'g')
        if source[1].attrib!=art[0].attrib:
            raise ValueError('Background mismatch')
        for a,b in zip(source[2:],art[1:],strict=True):
            attrs = dict(b.attrib)
            attrs['id'] = attrs['id'].removeprefix(f'f{START+i:05d}-')
            if a.attrib != attrs:
                raise ValueError('Path mismatch')
    write(OUTPUT, result)
    print('Checked',len(groups),'complete drawings and',len(list(root.iter(NS+'path'))),'unchanged paths.')


if __name__=='__main__':
    main()
