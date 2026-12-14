#!/usr/bin/env python3
"""Simulate unavailable encodings on the local test server and exercise recovery."""
import argparse, json, os
from pathlib import Path
from urllib.parse import urlsplit
from browser_wait import until
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--url',default='http://127.0.0.1:8769/')
p.add_argument('--engine',choices=('chrome','webkit'),default='chrome')
a=p.parse_args()
if urlsplit(a.url).hostname not in ('127.0.0.1','localhost'):
    p.error('Use tests/serve.py for these local failure simulations.')
out=ROOT/'work/site'/('recovery-'+a.engine)
out.mkdir(parents=True,exist_ok=True)
report={'passed':[],'errors':[]}
with sync_playwright() as pw:
    if a.engine=='chrome':
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
    else:
        kwargs={}
        if os.environ.get('WEBKIT_EXECUTABLE'): kwargs['executable_path']=os.environ['WEBKIT_EXECUTABLE']
        browser=pw.webkit.launch(headless=True,**kwargs)
    try:
        t=browser.new_page(viewport={'width':393,'height':852})
        t.set_default_timeout(20000)
        def action(label):
            print(label,flush=True)
            report['passed'].append(label)
        def click(label): t.get_by_role('button',name=label,exact=True).click()
        def playing(width):
            until(t, '''w=>{
                const v=document.querySelector("video")
                return !v.paused && !v.seeking && v.currentTime>.3 && v.videoWidth===w &&
                    document.getElementById("cover").hidden && !v.error
            }''',arg=width)
        for unavailable in (['8K'],['8K','4K'],['8K','4K','HD']):
            blocked=set(unavailable)
            def route(r):
                if any(f'landscape-{q}.mp4' in r.request.url for q in blocked): r.abort()
                else: r.continue_()
            t.on('pageerror',lambda e:report['errors'].append(str(e)))
            t.route('**/*.mp4',route)
            t.goto(a.url,wait_until='load')
            click('Mute')
            click('Playback quality, 4K')
            click('8K HEVC')
            click('Play')
            if len(blocked)==3:
                t.get_by_role('alert').wait_for()
                t.screenshot(path=out/'error.jpg',quality=90)
                t.locator('#get').click()
                t.get_by_role('dialog').wait_for()
                click('Close downloads')
                blocked.clear()
                click('Try again')
                playing(1920)
                action('Error offers download and retry. Playback resumes on retry.')
            else:
                expected=3840 if len(blocked)==1 else 1920
                playing(expected)
                if not t.locator('video').evaluate('v=>v.muted'): raise AssertionError('Lost mute state')
                action('Unavailable '+' and '.join(unavailable)+' switched to '+str(expected)+' px')
            click('Pause')
            t.unroute('**/*.mp4',route)
        if report['errors']: raise ValueError(report['errors'])
    finally:
        (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        t.screenshot(path=out/'last.jpg',quality=90)
        browser.close()
