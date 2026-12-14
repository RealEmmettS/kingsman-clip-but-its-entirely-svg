from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont
from io import BytesIO
import subprocess as sp
base=Path('motion')
src=base/'reference'
src.mkdir(exist_ok=True)
frames=list(range(9004,9118))
needs=[k for k in frames if not (src/f'{k}.jpg').is_file()]
if needs:sp.run(['./stills','input.mp4',str(src),'2560',*map(str,needs)],check=True)
def font(sz,b=False):return ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc',sz,index=1 if b else 0)
header=font(38,True);detail=font(24,True);mark=font(26)
def draw(pic,x,y,s,f,tone='#f6f1e8',anchor='lm'): ImageDraw.Draw(pic).text((x,y),s,font=f,fill=tone,anchor=anchor)
def area(pic,x,art):
 pic.paste(art.resize((1216,509),Image.Resampling.LANCZOS),(x,96))
 for q,(sx,sy,label) in enumerate([(91,180,'Door'),(665,17,'Face'),(1582,155,'Window and paneling')]):
  col=x+412*q
  draw(pic,col,650,label,detail,'#d8b985')
  pic.paste(art.crop((sx,sy,sx+392,sy+392)),(col,686))
with sync_playwright() as p:
 browser=p.chromium.launch(channel="chrome",headless=True)
 page=browser.new_page(viewport={'width':2560,'height':1072},device_scale_factor=1)
 enc=sp.Popen(['ffmpeg','-y','-nostdin','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','2560x1120','-framerate','24000/1001','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-an','-c:v','libx264','-crf','14','-preset','veryfast','-threads','6','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart','-video_track_timescale','24000','motion/door.mp4'],stdin=sp.PIPE)
 for k in frames:
  page.goto(Path(f'Frames/{k:05d}.svg').resolve().as_uri())
  page.evaluate("document.documentElement.setAttribute('width','2560');document.documentElement.setAttribute('height','1072')")
  vec=Image.open(BytesIO(page.screenshot())).convert('RGB')
  orig=Image.open(src/f'{k}.jpg').convert('RGB').crop((0,184,2560,1256))
  out=Image.new('RGB',(2560,1120),'#161718')
  draw(out,48,48,'Original',header);draw(out,1296,48,'SVG',header)
  draw(out,2512,48,f'Frame   {k:05d}',mark,'#d2cec6','rm')
  area(out,48,orig);area(out,1296,vec)
  if k in (9004,9100,9117):
   out.resize((1280,560),Image.Resampling.LANCZOS).save(f'test/detail{k}.jpg',quality=95)
  enc.stdin.write(out.tobytes())
 enc.stdin.close();assert enc.wait()==0
 browser.close()
