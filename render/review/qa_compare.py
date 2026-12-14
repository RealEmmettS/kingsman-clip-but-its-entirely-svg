from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
cases=[(2780,'The aisle'),(5780,'Movement'),(9100,'Paint and panel detail')]
root=Path('artifacts')
w=1200;pad=48;gap=20;h=502
y0=138
img=Image.new('RGB',(2*w+pad*2+gap,y0+(h+60)*3+27),'#161718')
draw=ImageDraw.Draw(img)
def ft(s,b=False):
 return ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc',s,index=1 if b else 0)
def label(x,y,text,sz,clr='#faf4e9',b=False):
 draw.text((x,y),text,font=ft(sz,b),fill=clr)
label(pad,23,'Free Bird   /   Frame comparisons',42,b=True)
label(pad,92,'ORIGINAL',24,'#ddb987',True);label(pad+w+gap,92,'SVG',24,'#ddb987',True)
for j,(k,s) in enumerate(cases):
 y=y0+j*(h+60)
 orig=Image.open(f'original/{k}.jpg').convert('RGB').crop((0,83,1152,565))
 vec=Image.open(f'checks/{k}.png').convert('RGB')
 img.paste(orig.resize((w,h),Image.Resampling.LANCZOS),(pad,y))
 img.paste(vec.resize((w,h),Image.Resampling.LANCZOS),(pad+w+gap,y))
 t=k*1001/24000
 label(pad,y+h+11,f'{k:05d}     /     {int(t//60)}:{t%60:05.2f}     /     {s}',24,'#c5c8c9')
img.save(root/'Free Bird - Frame Comparisons.jpg',quality=96,subsampling=0)
img.resize((1050,round(img.height*1050/img.width))).save('test/contact.jpg',quality=92)
