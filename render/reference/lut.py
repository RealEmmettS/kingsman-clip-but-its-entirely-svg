import numpy as np
def pq(n):
 m1=2610/16384
 m2=2523/32
 c1=3424/4096
 c2=2413/128
 c3=2392/128
 y=(np.maximum(n,0)/10000)**m1
 return ((c1+c2*y)/(1+c3*y))**m2
dim=65
b,g,r=np.mgrid[0:dim,0:dim,0:dim]/(dim-1)
Y=np.array([r.ravel(),g.ravel(),b.ravel()]).T
n=np.interp(Y*219+16,[16,20,25,30,38,58,78,98,118,138,158,178,198,218,235],[0,.008,.12,.45,1.56,7.7,17,29,45,70,108,170,253,350,415])
lut=n@np.array([[.627404,.329283,.043313],[.069097,.91954,.011362],[.016391,.088013,.895595]]).T
np.savetxt('hdr.cube',pq(lut),header='LUT_3D_SIZE 65',comments='',fmt='%.8f')
