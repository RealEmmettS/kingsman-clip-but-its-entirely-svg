from samples import test
import numpy as np
from PIL import Image
a=np.memmap('samples/pilot.raw',dtype=np.uint16,mode='r',shape=(len(test),482*1152*3//2))
xy=[]
for i,k in enumerate(test):
 rgb=np.asarray(Image.open('original/%d.jpg'%k).crop((0,83,1152,565))).astype('float32')
 y=a[i,:482*1152].reshape(482,1152).astype(float)
 u,v=((s.reshape(241,576).astype(float)-512) for s in np.split(a[i,482*1152:],2))
 def shrink(x):return (x[::2,::2]+x[1::2,::2]+x[::2,1::2]+x[1::2,1::2])*.25
 xy.append(np.dstack([shrink(y),u,v,shrink(rgb)])[::2,::2].reshape(-1,6))
data=np.concatenate(xy);data=data[np.argsort(data[:,0])]
x,y=data[:,:3],data[:,3:]
V=[]
for q in range(50,721,10):
 l,r=np.searchsorted(x[:,0],[q-18,q+18])
 if r-l<200:
  V.append(np.tile(np.array([0 if q<100 else 250,0,0,0,0,0,0,0],float)[:,None],(1,3)));continue
 Y,U,R=x[l:r].T
 Z=np.stack([np.ones_like(Y),Y-q,U,R,U**2*.01,U*R*.01,R**2*.01,(Y-q)*R*.01],axis=-1)
 D=y[l:r]
 beta=np.linalg.solve(Z.T@Z+np.diag([0,60,200,200,300,300,300,10000]),Z.T@D)
 for t in range(2):
  w=np.minimum(1,10/(np.max(abs(Z@beta-D),1,keepdims=True)+1e-5))**2
  beta=np.linalg.solve((Z*w).T@Z+np.diag([0,60,200,200,300,300,300,10000]),(Z*w).T@D)
 V.append(beta)
 print(q,np.round(beta[[0,2,3]].T,1).tolist())
V=np.array(V)
def lookup(x):
 i=np.clip(np.searchsorted(np.arange(50,721,10),x),1,len(V)-1)
 f=np.clip((x-50)/10-i+1,0,1)
 return V[i-1]*(1-f)+V[i]*f
with open('tone.h','w') as f:
 f.write('static constexpr float TONE[1024][6][3]={\n')
 for i in range(1024):
  co=lookup(min(i,640))[[0,2,3,4,5,6]].copy()
  co[0]=np.clip(co[0],0,246)
  co[3:]*=.01
  f.write('{'+','.join('{'+','.join('%.6ff'%v for v in row)+'}' for row in co)+'},\n')
 f.write('};\n')
