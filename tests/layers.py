#!/usr/bin/env python3
"""Inspect the doorway's exact geometry and animation steps with two independent browser engines."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from xml.etree import ElementTree

ROOT=Path(__file__).resolve().parents[1]
SVG='{http://www.w3.org/2000/svg}'
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--url',default=(ROOT/'docs/proof/09100-layers.svg').as_uri())
ap.add_argument('--name',default='layers')
args=ap.parse_args()
attributes=[p.attrib for p in ElementTree.parse(ROOT/'media/Comparisons/09100.svg').iter(SVG+'path')]
assert len(attributes)==41
with sync_playwright() as pw:
    for engine in ('chrome','webkit'):
        dest=ROOT/'work/site'/(args.name+'-'+engine)
        dest.mkdir(parents=True,exist_ok=True)
        if engine=='chrome':
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
        else:
            kw={}
            if os.environ.get('WEBKIT_EXECUTABLE'):
                kw['executable_path']=os.environ['WEBKIT_EXECUTABLE']
            browser=pw.webkit.launch(headless=True,**kw)
        page=browser.new_page(viewport={'width':1536,'height':864})
        if args.url.startswith('file:'):
            page.context.set_offline(True)
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto(args.url)
        page.wait_for_selector('path',state='attached')
        assert page.locator('image,video,foreignObject,script,use,iframe').count()==0
        actual=page.evaluate("""() => Array.from(document.querySelectorAll('path'),
            p=>Object.fromEntries([...p.attributes].map(a=>[a.name,a.value])))""")
        assert actual==attributes
        page.evaluate("document.querySelectorAll('svg').forEach(s=>s.pauseAnimations())")
        original=None
        report=[]
        for t,name,expected in [(1,'finished',41),(3,'outlines',41),(5,'background',0),(7,'first-shapes',7),
                                (9.9,'tone',19),(13.6,'tints',37),(15.4,'refined',41),(17,'final',41),(21,'loop',41)]:
            page.evaluate("t=>document.querySelectorAll('svg').forEach(s=>s.setCurrentTime(t))",t)
            page.evaluate('()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))')
            v=page.evaluate("""()=>[...document.querySelectorAll('path')].map(p=>getComputedStyle(p))
             .filter(s=>s.visibility==='visible').map(s=>[+s.fillOpacity,+s.strokeOpacity])""")
            print(engine,t,name,len(v),v[:1],flush=True)
            assert len(v)==expected
            if name in ('outlines','loop'):
                assert all(fill==0 and stroke==1 for fill,stroke in v)
            else:
                assert all(fill>0 and stroke==0 for fill,stroke in v)
            data=page.screenshot(path=dest/(name+'.jpg'),quality=95)
            if name in ('finished','final'):
                # The caption changes. Only the artwork must be identical.
                picture=page.screenshot(clip={'x':0,'y':104,'width':1536,'height':643})
                if name=='finished':original=picture
                else:assert picture==original
            report.append(dict(seconds=t,label=name,visible_paths=len(v),screenshot_sha256=hashlib.sha256(data).hexdigest()))
        assert not errors
        (dest/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        browser.close()
