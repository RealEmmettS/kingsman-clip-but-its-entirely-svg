#!/usr/bin/env python3
"""Play a pre-render from start to finish in an isolated Chrome session."""
import argparse, json, time
from pathlib import Path
from browser_wait import until
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--url',required=True)
p.add_argument('--name',default='playthrough')
p.add_argument('--portrait',action='store_true')
p.add_argument('--quality',choices=['4K','8K'],default='4K')
a=p.parse_args()
folder=ROOT/'work/site'/a.name
folder.mkdir(exist_ok=True,parents=True)
data={'quality':a.quality,'orientation':'portrait' if a.portrait else 'landscape','errors':[],'samples':[]}
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
    try:
        page=browser.new_page(viewport={'width':393,'height':852} if a.portrait else {'width':1536,'height':1024})
        page.on('pageerror',lambda e:data['errors'].append(str(e)))
        page.goto(a.url,wait_until='load',timeout=60000)
        def click(name): page.get_by_role('button',name=name,exact=True).click()
        if a.portrait: click('Portrait')
        if a.quality=='8K':
            click('Playback quality, 4K')
            click('8K HEVC')
        page.evaluate("""()=>{
          const v=document.querySelector('video')
          window.stalls=[]
          for(const event of ['waiting','playing','stalled','ended','error','pause','seeking'])
            v.addEventListener(event,()=>stalls.push([event,+v.currentTime.toFixed(4),Math.round(performance.now())]))
        }""")
        before=time.monotonic()
        click('Play')
        until(page, 'document.querySelector("video").currentTime > .2',timeout=90000)
        data['startup_seconds']=round(time.monotonic()-before,3)
        w,h=(3840,2160) if a.quality=='4K' else (7680,4320)
        expected=[h,w] if a.portrait else [w,h]
        while time.monotonic()-before<1200:
            sample=page.locator('video').evaluate("""v=>{
                const q=v.getVideoPlaybackQuality()
                return {time:v.currentTime,paused:v.paused,ended:v.ended,muted:v.muted,volume:v.volume,
                    size:[v.videoWidth,v.videoHeight],audioBytes:v.webkitAudioDecodedByteCount,
                    frames:q.totalVideoFrames,dropped:q.droppedVideoFrames,corrupted:q.corruptedVideoFrames,
                    counter:document.getElementById('frame').textContent,error:v.error?.code??null}
            }""")
            sample['wall_seconds']=round(time.monotonic()-before,3)
            data['samples'].append(sample)
            data['events']=page.evaluate('stalls')
            print(round(sample['time'],2),sample['frames'],'frames,',sample['dropped'],'dropped',flush=True)
            if sample['size']!=expected or sample['error'] or sample['muted'] or not sample['volume']:
                raise AssertionError(sample)
            if sample['ended']: break
            if len(data['samples'])>6 and sample['time']==data['samples'][-7]['time']: raise AssertionError('Playback stalled')
            until(page, 's=>{const v=document.querySelector("video");return v.ended || v.error || performance.now()>s}',arg=page.evaluate('performance.now()+15000'),timeout=30000,polling=200)
        if not sample['ended'] or sample['counter']!='11022' or data['errors']: raise AssertionError(sample)
        if not 459.7<=sample['time']<460 or sample['corrupted'] or not sample.get('audioBytes',1): raise AssertionError(sample)
        data['completed']=True
    finally:
        (folder/'report.json').write_text(json.dumps(data,indent=2)+'\n')
        browser.close()
