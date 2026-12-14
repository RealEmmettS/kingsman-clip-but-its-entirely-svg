import numpy as np
from subprocess import check_output,run
def pcm(f,s,n,start,d):
 raw=check_output(['ffmpeg','-loglevel','error','-ss',str(start),'-i',f,'-t',str(d),'-vn','-ar',str(s),'-ac',str(n),'-f','f32le','-'])
 return np.frombuffer(raw,'<f4').reshape(-1,n)
def frames(buf):
 p=0
 while p<len(buf):
  assert buf[p]==255 and buf[p+1]&240==240
  size=((buf[p+3]&3)<<11)+(buf[p+4]<<3)+(buf[p+5]>>5)
  assert size>7
  yield buf[p:p+size]
  p+=size
 assert p==len(buf)
def gain(db):return 10**(db/20)
def build(s,n,src,name):
 split=round(s*332.8/1024)
 pre=12
 start=(split-pre)*1024
 end=round(11023*1001/24000*s)
 out=np.zeros((end-start,n),np.float32)
 main=pcm(src,s,n,332,1.2)[start-332*s:]
 out[:len(main)]=main
 def mix(sound,addr,db,fade):
  off=round(addr*s)-start
  edge=max(0,-off)
  x=sound[edge:edge+len(out)-max(0,off)]*gain(db)
  if n==6:
   x=np.pad(x,((0,0),(0,4)))
   x*=gain(4.2)
  begin=max(0,off)
  v=out[begin:begin+len(x)]
  f0,f1=[round(t*s)-start-begin for t in fade]
  assert 0<=f0<f1<len(v)
  ramp=np.linspace(0,np.pi/2,f1-f0)[:,None]
  v[f0:f1]=v[f0:f1]*np.cos(ramp)+x[f0:f1]*np.sin(ramp)
  v[f1:]=x[f1:]
 b=pcm('interior.mp4',s,2,261,34)
 c=pcm('door.mp4',s,2,28,2.5)
 d=pcm('outside.mp4',s,2,0,93.5)
 mix(b,261+70.9787,-5.1,(332.84,333.05))
 mix(-c,28+336.88,7.3,(365.42,365.56))
 mix(d,366.3243,-2.8,(366.414,366.56))
 out[-int(s*.45):]*=np.cos(np.linspace(0,np.pi/2,int(s*.45)))[:,None]
 print(name,len(out),'abspeak',abs(out).max(),'timing',split*1024/s,end/s)
 if abs(out).max()>.95:
  x=abs(out)
  y=(x>.82)
  out[y]=np.sign(out[y])*(.82+.13*np.tanh((x[y]-.82)/.13))
 srcbytes=check_output(['ffmpeg','-loglevel','error','-i',src,'-vn','-map','0:a:0','-c','copy','-f','adts','-'])
 added=check_output(['ffmpeg','-loglevel','error','-f','f32le','-ar',str(s),'-ac',str(n),'-i','-','-c:a','aac','-b:a',('512k' if n==6 else '256k'),'-f','adts','-'],input=out.astype('<f4').tobytes())
 blocks=list(frames(srcbytes))[:split]+list(frames(added))[1+pre:]
 print(name,'packets',len(blocks),'predicted',int(np.ceil(end/1024)))
 assert len(blocks)==int(np.ceil(end/1024))
 with open(name+'.aac','wb') as f:
  for x in blocks:f.write(x)
 run(['ffmpeg','-v','error','-y','-i',name+'.aac','-c:a','copy','-bsf:a','aac_adtstoasc',name+'.m4a'],check=True)
build(48000,6,'surround.m4a','audio6')
build(44100,2,'ogfC61Swy44.preview.mp4','audio2')
