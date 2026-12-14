#!/usr/bin/env python3
"""Compare each visible picture in the animated SVG with the same standalone paths."""
from pathlib import Path
import argparse
import csv
import os
import json
import hashlib
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
FIRST=9088
FRAMES=ROOT/'media/Free Bird - SVG/Frames'
STEP=1001/6000
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--url',default=(ROOT/'docs/proof/doorway-motion.svg').as_uri())
ap.add_argument('--name',default='sequence')
ap.add_argument('--engine',choices=('chrome','webkit','both'),default='both')
opt=ap.parse_args()
with (ROOT/'checks/frame-index.csv').open(newline='') as f:
    index=list(csv.DictReader(f))
with sync_playwright() as pw:
    for engine in (['chrome','webkit'] if opt.engine=='both' else [opt.engine]):
        folder=ROOT/'work/site'/(opt.name+'-'+engine)
        folder.mkdir(exist_ok=True,parents=True)
        if engine=='chrome':
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
        else:
            kw={}
            if os.environ.get('WEBKIT_EXECUTABLE'):
                kw['executable_path']=os.environ['WEBKIT_EXECUTABLE']
            browser=pw.webkit.launch(headless=True,**kw)
        context=browser.new_context(viewport={'width':1536,'height':864},device_scale_factor=1)
        if opt.url.startswith('file:'):
            context.set_offline(True)
        animated=context.new_page()
        reference=context.new_page()
        animated.goto(opt.url,wait_until='load',timeout=90000)
        animated.evaluate('document.documentElement.pauseAnimations()')
        assert animated.locator('script,video,audio,img,image,use,foreignObject').count()==0
        assert animated.locator('g[id^="frame-"]').count()==24
        assert animated.locator('path').count()==980
        context.set_offline(True)
        report=[]
        clip=dict(x=0,y=104,width=1536,height=643)
        for i in range(25):
            n=FIRST+i%24
            name=f'{n:05d}.svg'
            position=(i+0.5)*STEP
            animated.evaluate('t=>document.documentElement.setCurrentTime(t)',position)
            animated.evaluate('()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))')
            ids=animated.locator('g[id^="frame-"]').evaluate_all("""nodes=>nodes.filter(x=>getComputedStyle(x).display!='none').map(x=>x.id)""")
            assert ids==['frame-'+str(n).zfill(5)], (position,ids)
            src=(FRAMES/name).read_bytes()
            assert hashlib.sha256(src).hexdigest()==index[n]['sha256']
            # Keep the identical affine display transform to avoid a different antialiasing origin.
            body=src.decode('ascii').split('</title>',1)[1].removesuffix('</svg>')
            reference.set_content('<!doctype html><body style="margin:0;background:#12100f">'
                                  '<svg width="1536" height="864" xmlns="http://www.w3.org/2000/svg">'
                                  f'<g transform="translate(0 104) scale(.25 {643.2/2576:.14f})" fill-rule="evenodd">'
                                  +body+'</g></svg></body>')
            assert reference.locator('path').count()==int(index[n]['paths'])
            if i in (0,6,12,18,23):
                animated.screenshot(path=folder/(name+'.jpg'),quality=96)
            a=animated.screenshot(clip=clip)
            b=reference.screenshot(clip=clip)
            if a!=b:
                (folder/'actual.png').write_bytes(a)
                (folder/'expected.png').write_bytes(b)
                raise AssertionError('Displayed picture differs at '+name)
            h=hashlib.sha256(a).hexdigest()
            report.append(dict(file=name,time=position,match=True,png_sha256=h))
            print(engine,name,'matched',h[:12],flush=True)
        assert len({row['png_sha256'] for row in report})==24
        assert report[-1]['png_sha256']==report[0]['png_sha256']
        (folder/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        browser.close()
