#!/usr/bin/env python3
"""Browser exercise for the local movie checker, including a one-byte control.

The optional mutation is an in-memory Blob assembled from slices by the browser.
The user's movies are always opened read-only.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--silent', type=Path, required=True, help='Isolated silent render')
    parser.add_argument('--engine', choices=['chrome', 'webkit'], default='chrome')
    parser.add_argument('--url', default=(ROOT / 'Check the movies.html').as_uri())
    parser.add_argument('--name', default='check-movies')
    parser.add_argument('--all', action='store_true', help='Also test the other full-size editions')
    parser.add_argument('--controls', action='store_true', help='Test a changed picture and container')
    parser.add_argument('--library', type=Path, default=ROOT, help='Folder containing the media directory')
    args = parser.parse_args()
    output = ROOT / 'work/site' / (args.name + '-' + args.engine)
    output.mkdir(parents=True, exist_ok=True)
    results = dict(engine=args.engine, offline=args.url.startswith('file:'), tests=[], errors=[], passed=False)

    def movie(key):
        r = json.loads((ROOT / 'checks/movies' / (key + '.json')).read_text())
        return args.library / r['file']

    with sync_playwright() as tools:
        if args.engine == 'chrome':
            browser = tools.chromium.launch(channel='chrome', headless=True, args=['--mute-audio'])
        else:
            kw = {}
            if os.environ.get('WEBKIT_EXECUTABLE'):
                kw['executable_path'] = os.environ['WEBKIT_EXECUTABLE']
            browser = tools.webkit.launch(headless=True, **kw)
        try:
            page = browser.new_page()
            page.on('pageerror', lambda exc: results['errors'].append(str(exc)))
            if results['offline']:
                page.context.set_offline(True)
            page.goto(args.url, wait_until='load', timeout=90000)
            assert page.evaluate('typeof check === "function" && typeof movieChecks === "object"')
            assert not page.locator('video,audio,object,iframe,img').count()
            page.context.set_offline(True)
            traffic = []
            page.on('request', lambda req: traffic.append(urlparse(req.url).path))
            assert page.locator('#pick').is_visible()
            assert page.evaluate("!!globalThis.crypto?.subtle")
            results['catalog_sha256'] = hashlib.sha256(page.evaluate(
                'JSON.stringify(movieChecks)').encode()).hexdigest()

            def screenshots(stage):
                for w, h in ((1440, 1080), (393, 852), (320, 658)):
                    page.set_viewport_size({'width': w, 'height': h})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    if w > 320:
                        height = page.evaluate('document.documentElement.scrollHeight')
                        page.set_viewport_size({'width': w, 'height': height})
                        page.wait_for_timeout(120)
                        page.screenshot(path=output / f'{stage}-{w}.jpg', quality=88)
                page.set_viewport_size({'width': 1440, 'height': 1080})

            def verify(label, sources, expected, amend=None):
                start = time.monotonic()
                if amend:
                    page.evaluate("""() => {
                      const el = document.createElement('input');
                      el.id='control'; el.type='file'; el.multiple=true; el.hidden=true;
                      document.body.append(el);
                    }""")
                    page.locator('#control').set_input_files(sources)
                    page.evaluate("""async mode => {
                      const el = document.getElementById('control');
                      const [a, b] = el.files;
                      const pos = mode === 'picture' ? movieChecks.pictures.find(p => p[0] === 9100)[2] + 7 : 0;
                      const data = new Uint8Array(await b.slice(pos, pos + 1).arrayBuffer());
                      data[0] ^= 1;
                      const modified = new File([b.slice(0,pos),data,b.slice(pos+1)], 'modified.mp4');
                      el.remove();
                      void check([a, modified]);
                    }""", amend)
                else:
                    page.locator('#input').set_input_files(sources, timeout=120000)
                page.locator('#results article').first.wait_for(state='attached')
                page.locator('#pick').wait_for(state='visible', timeout=600000)
                items = page.locator('#results article').evaluate_all("""els => els.map(e => ({
                  state: e.dataset.state, amount:e.querySelector('output').textContent,
                  detail:e.querySelector('p').textContent,
                  tail:e.querySelector('p:last-child').textContent
                }))""")
                info = dict(test=label, items=items, seconds=round(time.monotonic()-start, 2))
                print(label, [item['state'] for item in items], info['seconds'], flush=True)
                results['tests'].append(info)
                assert [i['state'] for i in items] == expected, info
                assert page.locator('#pick').is_visible()
                return items

            screenshots('ready')
            pair = [movie('4k'), args.silent.resolve()]
            data = verify('two complete movies', list(reversed(pair)), ['match'] * 3)
            assert data[0]['amount'] == '11,023 / 11,023'
            assert all('11,023 of 11,023' in i['tail'] for i in data[1:])
            screenshots('complete')
            verify('unknown size', [dict(name='wrong.mp4', mimeType='video/mp4', buffer=b'no')], ['error'])
            if args.controls:
                data = verify('changed picture', pair, ['error', 'match', 'error'], 'picture')
                assert data[0]['amount'] == '11,022 / 11,023' and '09100' in data[0]['detail']
                assert '09100' in data[-1]['tail']
                data = verify('changed container', pair, ['match', 'match', 'error'], 'header')
                assert data[0]['amount'] == '11,023 / 11,023'
                assert '11,023 of 11,023' in data[-1]['tail']
                verify('master alone', [pair[0]], ['match'])
            if args.all:
                others = [movie(key) for key in ('preview', 'web-4k', 'web-8k', '4k-portrait',
                                                  '8k-portrait', '8k', '16k')]
                verify('all other editions', others, ['match'] * len(others))
            assert not results['errors'] and not traffic, (results['errors'], traffic)
            results['requests_during_scan'] = traffic
            results['passed'] = True
        finally:
            browser.close()
            (output / 'result.json').write_text(json.dumps(results, indent=2) + '\n')


if __name__ == '__main__':
    main()
