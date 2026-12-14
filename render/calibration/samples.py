import subprocess as sp,numpy as np
test=[65,580,845,1200,1650,1910,2450,2551,2780,2900,3004,3240,3550,3976,4048,4700,5300,5780,6730,7350,7920,8220,8600,8900,9100,9550,10310,10950]
def grab(start,n,filename):
 sp.run(['ffmpeg','-v','error','-hwaccel','videotoolbox','-ss',f'{start*1001/24000:.7f}','-i','input.mp4','-an','-vf','crop=3840:1608:0:276,scale=1152:482:flags=area,format=yuv420p10le','-frames:v',str(n),'-f','rawvideo','-y',filename],check=True)
if __name__=='__main__':
 with open('samples/pilot.raw','wb') as writer:
  for k in test:
   name='samples/temp.raw'
   grab(k,1,name)
   frame=np.fromfile(name,np.uint16);writer.write(frame.tobytes())
   y=frame[:1152*482];u,v=np.split(frame[1152*482:],2)
   print(k,*[np.percentile(ch,[1,10,30,50,70,90,99]).astype(int) for ch in [y,u,v]],flush=True)
