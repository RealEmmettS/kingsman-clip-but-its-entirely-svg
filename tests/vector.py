#!/usr/bin/env python3
"""Exercise the separate offline SVG viewer in a network-disabled browser."""
from pathlib import Path
import argparse,json,os
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--player',type=Path,default=ROOT/'media/Free Bird - SVG/Free Bird.svg')
p.add_argument('--engine',choices=('chrome','webkit'),default='chrome')
p.add_argument('--name',default='vector')
args=p.parse_args()
folder=ROOT/'work/site'/(args.name+'-'+args.engine)
folder.mkdir(exist_ok=True,parents=True)
result={'loaded':[],'errors':[]}
with sync_playwright() as pw:
    if args.engine=='chrome': browser=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
    else:
        kw={}
        if os.environ.get('WEBKIT_EXECUTABLE'): kw['executable_path']=os.environ['WEBKIT_EXECUTABLE']
        browser=pw.webkit.launch(headless=True,**kw)
    try:
        page=browser.new_page(viewport={'width':1280,'height':720},offline=True)
        page.on('pageerror',lambda e:result['errors'].append(str(e)))
        page.goto(args.player.resolve().as_uri(),wait_until='load',timeout=45000)
        page.wait_for_function('typeof pool!=="undefined" && pool.get(0)?.loaded')
        def frame(key,i):
            page.keyboard.press(key)
            page.wait_for_function("""i=>A.paused && current===i && wanted===i && active?.loaded &&
              active.el.style.visibility==="visible" && active.el.getAttribute('href')==='Frames/'+String(i).padStart(5,'0')+'.svg' &&
              document.getElementById('scene').style.visibility!=='hidden' && document.getElementById('movie').style.opacity!=='1'""",arg=i)
            result['loaded'].append(i)
        page.keyboard.press('m')
        page.keyboard.press('Space')
        page.wait_for_function('A.muted && !A.paused && A.currentTime>1 && !live && canWatch && A.videoWidth===1920')
        result['smooth']=True
        frame('d',9100)
        page.screenshot(path=folder/'doorway.jpg',quality=95)
        frame('ArrowRight',9101)
        frame('ArrowLeft',9100)
        frame('Shift+ArrowLeft',9076)
        for key,i in [('1',0),('2',2550),('3',7765),('4',8766),('End',11022),('Home',0)]:
            frame(key,i)
        page.keyboard.press('v')
        page.keyboard.press('Space')
        page.wait_for_function('live && !A.paused && A.currentTime>.6 && current>1 && active?.loaded && document.getElementById("movie").style.opacity==="0"')
        result['live']=page.evaluate('({drawing:current,clock:wanted,rate:A.playbackRate})')
        frame('d',9100)
        if result['errors']: raise ValueError(result['errors'])
        result['complete']=True
        print(args.engine,result)
    finally:
        (folder/'report.json').write_text(json.dumps(result,indent=2)+'\n')
        page.screenshot(path=folder/'last.jpg',quality=92)
        browser.close()
