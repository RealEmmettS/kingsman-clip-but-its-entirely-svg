from pathlib import Path
import numpy as np,csv
import statistics as st
n=11023; h=160;w=384
A=np.memmap('sourceQA.luma',np.uint16,'r',shape=(n,h*w))
B=np.memmap('movieQA.luma',np.uint16,'r',shape=(n,h*w))
tbl=np.interp(np.arange(1024),np.arange(60,661,20),[0,0.1,1.,2.1,4.7,8.4,13.4,17.8,21.9,26.8,32,38,44.6,51.7,60.2,69.4,79.5,90.6,103.2,117,132.3,149.5,165.5,184.7,202.3,216,227.9,237.6,243.7,247,248]).astype('float32')
out=[]
for i in range(0,n,32):
 x=tbl[A[i:i+32]]
 y=((B[i:i+32].astype('float32')-64)*(255/876)).clip(0,255)
 if i==0:xx=x[0];yy=y[0]
 dx=np.abs(np.diff(x,axis=0,prepend=xx[None])).mean(1)
 dy=np.abs(np.diff(y,axis=0,prepend=yy[None])).mean(1)
 xx=x[-1];yy=y[-1]
 e=np.abs(x-y).mean(1)
 hotspot=((x<208)&(y>=235)).mean(1)
 a=x-x.mean(1,keepdims=True);b=y-y.mean(1,keepdims=True)
 cc=(a*b).mean(1)/np.maximum(.00001,np.sqrt((a*a).mean(1)*(b*b).mean(1)))
 out.extend(zip(e,cc,dx,dy,dy-dx,hotspot))
T=np.array(out)
for k,name in enumerate(['mae','correlation','dsrc','dvid','variation','high']):
 v=T[:,k]
 print(name,'median',np.median(v),'mean',v.mean(),'min',v.min(),'max',v.max(),'at max',v.argmax(),'at min',v.argmin())
print('lowest cc',np.argsort(T[:,1])[:15])
print('highest motion deltas',np.argsort(abs(T[:,4]))[-15:])
print('repeated video when reference moved > 1',np.where((T[:,3]<.01)&(T[:,2]>1))[0])
print('strong changes in just one signal',np.where(((T[:,2]>17)&(T[:,3]<8))|((T[:,2]<8)&(T[:,3]>17)))[0])
with open('render-checks.csv','w',newline='') as f:
 c=csv.writer(f);c.writerow(['frame','mean_absolute_luma_difference','luma_correlation','source_frame_change','render_frame_change','difference_in_change','extra_bright_fraction'])
 for i,r in enumerate(out):c.writerow([i]+['%.7f'%x for x in r])
