#!/usr/bin/env python3
"""Test the four real browser downloads. Delete test copies after checking their full SHA-256."""
import argparse, hashlib, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--url',required=True)
p.add_argument('--name',default='downloads')
p.add_argument('--quick',action='store_true',help='Cancel downloads after the browser recognizes the attachments')
a=p.parse_args()
folder=ROOT/'work/site'/a.name
folder.mkdir(exist_ok=True,parents=True)
results=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'],downloads_path=str(folder))
    try:
        page=browser.new_page(viewport={'width':393,'height':852},accept_downloads=True)
        page.goto(a.url,wait_until='load',timeout=60000)
        page.get_by_role('button',name='Download',exact=True).click()
        dialog=page.get_by_role('dialog')
        for mode in ('landscape','portrait'):
            dialog.get_by_role('button',name=mode.title(),exact=True).click()
            for res in ('4K','8K'):
                group=('web-'+res.lower()) if mode=='landscape' else (res.lower()+'-portrait')
                item=json.loads((ROOT/'checks/release'/(group+'.json')).read_text())
                if len(item['assets'])!=1: raise ValueError('Expected a one-click download')
                asset=item['assets'][0]
                link=dialog.get_by_role('link',name=f'Download {res} {mode} MP4')
                target=link.get_attribute('href')
                if a.url.startswith('https:') and not target.endswith('/'+asset['name']):
                    raise ValueError('Unexpected URL for '+group)
                print('Testing',group,asset['bytes'],flush=True)
                with page.expect_download(timeout=90000) as pending:
                    link.click()
                download=pending.value
                try:
                    info={'edition':group,'filename':download.suggested_filename,'declared_bytes':asset['bytes']}
                    if not info['filename'].lower().endswith('.mp4'): raise ValueError(info['filename'])
                    if a.quick:
                        download.cancel()
                    else:
                        if download.failure(): raise ValueError('Browser download failed for '+group)
                        path=download.path()
                        with path.open('rb') as f:
                            digest=hashlib.file_digest(f,'sha256').hexdigest()
                        if path.stat().st_size!=asset['bytes'] or digest!=item['sha256']: raise ValueError(group)
                        info['verified_sha256']=digest
                        info['verified_bytes']=path.stat().st_size
                finally:
                    download.delete()
                results.append(info)
                (folder/'report.json').write_text(json.dumps(results,indent=2)+'\n')
                print('Passed',group,flush=True)
    finally:
        browser.close()
if len(results)!=4: raise AssertionError('Four expected downloads')
