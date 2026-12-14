#!/usr/bin/env python3
"""Test real SVG DOM manipulation, file hashes and network independence."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from browser_wait import until
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FRAMES = ROOT/'media/Free Bird - SVG/Frames'


def test(page, args):
    with (ROOT/'checks/frame-index.csv').open(newline='') as f:
        records = list(csv.DictReader(f))
    output = ROOT/'work/site'/(args.name+'-'+args.engine)
    output.mkdir(parents=True, exist_ok=True)
    offline = args.url.startswith('file:')
    evidence = dict(offline=offline, engine=args.engine, drawings=[], errors=[], remote_requests=[])
    page.on('pageerror', lambda exc: evidence['errors'].append(str(exc)))
    page.on('request', lambda r: evidence['remote_requests'].append(r.url) if r.url.startswith('http') else None)
    if offline:
        page.context.set_offline(True)
    page.set_default_timeout(45000)
    page.goto(args.url, wait_until='load', timeout=90000)

    def checked(n):
        row = records[n]
        until(page, "v => document.getElementById('digest').textContent === v", arg=row['sha256'])
        assert page.locator('#art path').count() == int(row['paths'])
        assert page.locator('img, image, video, audio, canvas, iframe, object, foreignObject, use').count() == 0
        assert page.locator('#art svg').count() == 1 and page.locator('#art rect').count() == 1
        evidence['drawings'].append(row['file'])
        print('Verified', row['file'], flush=True)

    def resize(w, h):
        page.set_viewport_size(dict(width=w, height=h))
        overflow = page.evaluate('() => document.documentElement.scrollWidth - innerWidth')
        assert overflow <= 0, (w, overflow)

    def screenshot(name):
        page.screenshot(path=output/(name+'.jpg'), quality=96)

    try:
        checked(9100)
        for w, h in [(1536,1100), (960,880), (768,912), (393,852), (320,680)]:
            resize(w,h)
            if w in (1536,393):
                screenshot('inspector-'+str(w))
        resize(1360,1050)
        page.locator('#prev').click()
        checked(9099)
        page.locator('#next').click()
        checked(9100)
        page.keyboard.press('ArrowRight')
        checked(9101)
        for n in (11022,0,2780,9100):
            page.locator('#frame').select_option(str(n))
            checked(n)
        assert page.locator('#art path:visible').count() == 41
        page.locator('#blank').click()
        assert not page.locator('#art path:visible').count()
        assert page.locator('#art rect').get_attribute('fill') == '#07090e'
        screenshot('base')
        page.locator('#tone').click()
        assert page.locator('#art path:visible').count() == 19
        screenshot('tones')
        page.locator('#reset').click()
        page.locator('[data-mode="wire"]').click()
        screenshot('outlines')
        page.locator('[data-zoom="4"]').click()
        assert page.locator('#art>svg').get_attribute('viewBox')=='2304 966 1536 644'
        page.locator('[data-mode="one"]').click()
        assert page.locator('#art path:visible').count() == 1
        page.locator('#id').select_option('tone-031')
        assert page.locator('#art path:visible').get_attribute('id')=='tone-031'
        page.locator('#color').evaluate("""input => {input.value = '#ff0099'; input.dispatchEvent(new Event('input'))}""")
        assert page.locator('#art #tone-031').get_attribute('fill') == '#ff0099'
        page.locator('#undo').click()
        assert page.locator('#art #tone-031').get_attribute('fill') != '#ff0099'
        page.locator('#reset').click()
        with page.expect_download() as response:
            page.locator('#save').click()
        file = response.value
        assert file.suggested_filename == '09100.svg'
        assert hashlib.sha256(file.path().read_bytes()).hexdigest() == records[9100]['sha256']
        evidence['original_download_sha256'] = records[9100]['sha256']
        if (FRAMES/'00461.svg').exists():
            page.locator('#import').set_input_files(str(FRAMES/'00461.svg'))
            checked(461)
        page.locator('#import').set_input_files(dict(name='09100.svg',mimeType='image/svg+xml',
            buffer=b'<svg xmlns="http://www.w3.org/2000/svg"><image/></svg>'))
        page.locator('#notice').wait_for(state='visible')
        assert 'differs' in page.locator('#notice').inner_text()
        assert page.locator('#art image').count()==0
        evidence['different_file_rejected'] = True
        page.locator('#frame').select_option('9100')
        checked(9100)
        if offline:
            assert not evidence['remote_requests']
        assert not evidence['errors']
        evidence['passed']=True
    finally:
        (output/'result.json').write_text(json.dumps(evidence,indent=2)+'\n')
        print(evidence,flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--engine',choices=('chrome','webkit'),default='chrome')
    ap.add_argument('--url',default=(ROOT/'Inspect SVG frames.html').as_uri())
    ap.add_argument('--name',default='inspector')
    args=ap.parse_args()
    with sync_playwright() as driver:
        if args.engine=='chrome':
            browser=driver.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
        else:
            kw={}
            if os.environ.get('WEBKIT_EXECUTABLE'):
                kw['executable_path']=os.environ['WEBKIT_EXECUTABLE']
            browser=driver.webkit.launch(headless=True,**kw)
        try:
            page=browser.new_page(accept_downloads=True)
            test(page,args)
        finally:
            browser.close()


if __name__=='__main__':
    main()
