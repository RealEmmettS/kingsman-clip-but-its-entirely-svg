#!/usr/bin/env python3
"""Repeatable smoke/regression tests for this project's own viewer in an isolated headless engine."""
import argparse, json, os
from pathlib import Path
from browser_wait import until
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
def test(page,options):
    base=ROOT/'work/site'/options.name
    base.mkdir(exist_ok=True,parents=True)
    results={'url':options.url,'engine':options.engine,'sizes':[],'actions':[],'errors':[]}
    offline=options.url.startswith('file:')
    if offline:
        page.context.set_offline(True)
        results['url']='Watch Free Bird.html'
    def ok(value,label):
        if not value: raise AssertionError(label)
        print(label,flush=True);results['actions'].append(label)
    def shot(label):
        page.screenshot(path=base/(label+'.jpg'),quality=96)
    def change(w,h):
        page.set_viewport_size({'width':w,'height':h})
        until(page, '([w,h])=>innerWidth===w&&innerHeight===h',arg=[w,h])
        page.evaluate('() => document.fonts.ready')
        boxes=page.evaluate('''() => {
          const result = {}
          for (const name of ['header','.brand','.actions','#stage','#controls','#chapters','footer']) {
            const {x,y,width,height}=document.querySelector(name).getBoundingClientRect()
            result[name]=[x,y,width,height].map(a=>Math.round(a))
          }
          result.overrun=document.documentElement.scrollWidth-innerWidth
          return result
        }''')
        if boxes['overrun']>0: raise AssertionError((w,h,boxes))
        results['sizes'].append([w,h,boxes])
    def button(name): return page.get_by_role('button',name=name,exact=True)
    def frame(): return int(page.locator('#frame').inner_text())
    def seeked(condition='true'):
        until(page, '''()=>{const v=document.getElementById("film");return v.readyState>=2 && !v.seeking &&
            document.getElementById("cover").hidden && ('''+condition+''')}''',timeout=60000)
    page.on('pageerror',lambda e:results['errors'].append(str(e)))
    page.goto(options.url,wait_until='load',timeout=60000)
    until(page, "document.querySelector('#cover img').naturalWidth===3840")
    try:
        for w,h in [(1536,1024),(1920,1080),(1280,720),(1024,768),(810,1080),(393,852),(320,568),(844,390),(568,320)]:
            change(w,h)
            if w in (1536,393,844,320,568): shot('landscape-'+str(w))
        ok(True,'All tested viewports fit horizontally')
        for name,target in [('inspect','Inspect%20SVG%20frames.html' if offline else '/proof/'),
                            ('verify','Check%20the%20movies.html' if offline else '/proof/check/')]:
            if options.folder and offline:
                target = '03%20-%20Proof/' + target
            ok(page.locator('#'+name).get_attribute('href') == target,'Linked '+name+' tool')
        change(393,852)
        button('Files' if offline else 'Download').click()
        dialog=page.get_by_role('dialog')
        ok(dialog.is_visible(),'Opened download dialog')
        shot('mobile-download')
        links=[]
        for mode in ['Landscape','Portrait']:
            dialog.get_by_role('button',name=mode,exact=True).click()
            anchors=dialog.get_by_role('link',name='Open' if offline else 'Download')
            count=3 if offline and mode=='Landscape' else 2
            ok(anchors.count()==count if options.full or not offline else anchors.count()>=1,'Available '+mode.lower()+' MP4 links')
            for a in anchors.all():
                links.append(a.get_attribute('href'))
        ok(len(set(links))==len(links),'Every rendition has its own link')
        results['downloads']=links
        page.keyboard.press('Escape')
        ok(not dialog.is_visible(),'Escape closes the dialog')
        button('Portrait').click()
        shot('portrait-mobile')
        button('Landscape').click()
        change(1536,1024)
        button('Mute').click()
        button('Play').click()
        seeked('v.currentTime > 0.35')
        ok(page.locator('#quality').inner_text().strip()=='4K','Starts with the 4K stream')
        ok(page.locator('video').evaluate('v=>v.videoWidth===3840 && v.muted'),'Native width and mute state')
        results['source']='local' if offline else 'web'
        ok(page.locator('video').evaluate('v=>v.currentSrc.startsWith("file:")')==offline,'Playback uses the correct source')
        tracks=page.locator('video').evaluate('v=>v.audioTracks?.length || 0')
        results['selectable_audio_tracks']=tracks
        if tracks==2:
            button('Switch to surround sound').click()
            ok(page.locator('video').evaluate('''(v, index)=>v.audioTracks[index].enabled && !v.audioTracks[1-index].enabled''',0 if offline else 1),'Selected 5.1 audio')
            button('Switch to stereo').click()
            ok(page.locator('video').evaluate('''(v, index)=>v.audioTracks[index].enabled && !v.audioTracks[1-index].enabled''',1 if offline else 0),'Selected stereo audio')
        button('Files' if offline else 'Download').click()
        ok(page.locator('video').evaluate('v=>v.paused'),'Opening the file chooser pauses playback')
        button('Close downloads').click()
        seeked('!v.paused')
        ok(True,'Playback resumes after dismissal')
        button('Pause').click()
        ok(frame()>0,'Clock advances and pause works')
        page.locator('[data-frame="8766"]').click()
        seeked('v.currentTime>365.6')
        button('Pause').click()
        ok(8766<=frame()<9050,'Chapter seek reached the exterior')
        shot('outside')
        page.locator('#stage').click()
        seeked('!v.paused')
        button('Pause').click()
        page.locator('#screen').press('.')
        seeked('v.paused')
        f=frame()
        page.locator('#screen').press(',')
        seeked('v.paused')
        ok(frame()==f-1,'Keyboard steps back one frame')
        button('Playback quality, 4K').click()
        button('HD H.264').click()
        seeked('v.videoWidth===1920')
        ok(abs(frame()-f)<=2,'HD switch preserves the frame')
        button('Playback quality, HD').click()
        button('4K H.264').click()
        seeked('v.videoWidth===3840')
        ok(abs(frame()-f)<=2,'4K switch preserves the frame')
        if options.full or offline:
            button('Portrait').click()
            seeked('v.videoHeight===3840')
            ok(abs(frame()-f)<=2,'9:16 switch preserves the frame')
            change(393,852)
            rect=page.locator('#stage').bounding_box()
            ok(abs(rect['width']/rect['height']-9/16)<.001,'Mobile portrait stage fits the exact 9:16 composition')
            shot('portrait-frame')
            change(1536,1024)
            button('Landscape').click()
            seeked('v.videoWidth===3840')
            ok(abs(frame()-f)<=2,'Landscape switch preserves the frame')
        if options.full:
            button('Playback quality, 4K').click()
            button('8K HEVC').click()
            seeked('v.videoWidth===7680 || v.videoWidth===3840')
            results['hevc_width']=page.locator('video').evaluate('v=>v.videoWidth')
            ok(abs(frame()-f)<=2,'8K or its compatibility fallback preserves the frame')
            button('Portrait').click()
            if results['hevc_width']!=7680:
                button('Playback quality, 4K').click()
                button('8K HEVC').click()
            seeked('v.videoHeight===7680 || v.videoHeight===3840')
            results['hevc_portrait_height']=page.locator('video').evaluate('v=>v.videoHeight')
            ok(abs(frame()-f)<=2,'8K portrait or fallback preserves the frame')
            button('Landscape').click()
            seeked('v.videoWidth===7680 || v.videoWidth===3840')
            ok(abs(frame()-f)<=2,'Return to landscape without a time jump')
        rect=page.locator('#seek').bounding_box()
        page.mouse.click(rect['x']+rect['width']*.6,rect['y']+rect['height']*.5)
        seeked('v.currentTime>270 && v.currentTime<282')
        ok(abs(frame()-6613)<90,'Timeline seeks to 60 percent')
        button('Full screen').click()
        until(page, "!!document.fullscreenElement || document.querySelector('#player').classList.contains('expanded')")
        shot('fullscreen')
        button('Exit full screen').click()
        ok(True,'Full screen enters and exits')
        page.locator('#screen').press('End')
        seeked('v.currentTime>459.7')
        ok(frame()==11022,'Last frame reachable')
        page.locator('#screen').press('Home')
        seeked('v.currentTime<.05')
        ok(frame()==0,'First frame reachable')
        ok(not results['errors'],'No runtime errors')
    finally:
        (base/'report.json').write_text(json.dumps(results,indent=2)+'\n')
        if results['errors']: print(results['errors'])
        shot('last-state')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default='http://127.0.0.1:8769/')
    p.add_argument('--engine',choices=['chrome','webkit'],default='chrome')
    p.add_argument('--name',default='browser')
    p.add_argument('--full',action='store_true',help='Require complete full-duration portrait and 8K editions')
    p.add_argument('--folder',action='store_true',help='Expect the numbered delivery folders')
    options=p.parse_args()
    with sync_playwright() as pw:
        if options.engine=='chrome':
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
        else:
            kw={}
            if os.environ.get('WEBKIT_EXECUTABLE'): kw['executable_path']=os.environ['WEBKIT_EXECUTABLE']
            browser=pw.webkit.launch(headless=True,**kw)
        try:
            page=browser.new_page(viewport={'width':1536,'height':1024},device_scale_factor=1)
            page.set_default_timeout(12000)
            test(page,options)
        finally: browser.close()
