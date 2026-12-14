from playwright.sync_api import sync_playwright
from pathlib import Path
import subprocess as sp,sys
from PIL import Image,ImageDraw
ids=[int(q) for q in sys.argv[2:]]
size=1152
ref=Path('original')
need=[k for k in ids if not (ref/f'{k}.jpg').exists()]
if need:sp.run(['./stills','input.mp4','original',str(size),*map(str,need)],check=True)
with sync_playwright() as p:
 browser=p.chromium.launch(channel="chrome",headless=True)
 page=browser.new_page(viewport={'width':size,'height':482},device_scale_factor=1)
 page.on("pageerror",lambda e: print('ERROR',e))
 page.on("console",lambda e: print(e.type,e.text[:150]))
 combined=Image.new('RGB',(size*2,len(ids)*486),(17,17,17))
 for j,k in enumerate(ids):
  fname=Path('checks')/f'{k}.png'
  if not fname.exists():
   page.goto(Path(f'Frames/{k:05d}.svg').resolve().as_uri())
   page.evaluate("document.documentElement.setAttribute('width','1152');document.documentElement.setAttribute('height','482')")
   page.screenshot(path=str(fname))
  i=Image.open(ref/f'{k}.jpg').convert('RGB').crop((0,83,1152,565))
  combined.paste(i,(0,j*486));combined.paste(Image.open(fname),(size,j*486))
 browser.close()
 combined.resize((1440,len(ids)*304),Image.Resampling.LANCZOS).save('test/'+sys.argv[1]+'.jpg',quality=94,subsampling=0)
