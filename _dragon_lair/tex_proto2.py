import numpy as np
from PIL import Image
from pathlib import Path
from scipy.ndimage import gaussian_filter
N=1024
COLS=14; ROWS=18
y,x=np.mgrid[0:N,0:N]/N
X=x*COLS; Y=y*ROWS
Yc=Y-0.5
j0=np.floor(Yc).astype(int)
X_=X
rng=np.random.default_rng(123)
# per-cell random properties, indexed [row, col]
jit_x=rng.normal(0,.05,(ROWS,COLS)).astype(np.float32)
jit_y=rng.normal(0,.05,(ROWS,COLS)).astype(np.float32)
size_x=rng.normal(1,.07,(ROWS,COLS)).astype(np.float32)
size_y=rng.normal(1,.07,(ROWS,COLS)).astype(np.float32)
rot=rng.normal(0,.14,(ROWS,COLS)).astype(np.float32)
hue=rng.random((ROWS,COLS)).astype(np.float32)

best_h=np.zeros((N,N),dtype=np.float32)
best_z=np.full((N,N),-1e9,dtype=np.float32)
# additional candidates rows and cols
for dj in (-1,0,1):
    j=j0+dj
    jm=j%ROWS
    offset=0.5*(j%2)
    Xr=X_-offset-0.5
    i0=np.floor(Xr).astype(int)
    for k in (0,1):
        i=i0+k; im=i%COLS
        dx=Xr-i-jit_x[jm,im]
        dy=Yc-j-jit_y[jm,im]
        # rotate ellipsoid a little
        ang=rot[jm,im]; ca=np.cos(ang); sa=np.sin(ang)
        dxr=dx*ca+dy*sa; dyr=-dx*sa+dy*ca
        # scale radii in cell units; taller than wide
        rx=.44*size_x[jm,im]; ry=.72*size_y[jm,im]
        # tear-drop width tapers toward bottom (dyr positive down)
        v=dyr/ry
        wenv=np.sqrt(np.clip(1-v*v,0,1))
        ww=wenv*(1-0.28*np.clip(v,0,1))  # narrower at bottom
        u=dxr/np.maximum(rx*ww,1e-5)
        h=np.clip(1-u*u,0,1)*(1-np.clip(v*v,0,1))
        # central keel
        h+=.25*np.exp(-(dxr/(rx*.10))**2)*wenv
        # scale lip raised at lower edge (slightly)
        h+=.10*np.exp(-((v-.78)/.10)**2)*np.clip(1-u*u,0,1)
        # mask shape footprint (avoid inward-taper artifacts)
        h=np.where((np.abs(v)<1)&(np.abs(dxr)<rx*np.maximum(ww,1e-4)),h,0).astype(np.float32)
        # z-order: lower rows occlude higher. Use dy? candidate row j relative to j0
        zkey=(j-j0)*1.2
        mask=h>0
        win=mask&(zkey>best_z)
        best_h=np.where(win,h,best_h)
        best_z=np.where(win,zkey,best_z)
# fine surface noise
rng2=np.random.default_rng(5)
def noise(x,y,res,seed):
    r=np.random.default_rng(seed); g=r.normal(size=(res,res)).astype(np.float32)
    fx=x*res; fy=y*res; i=np.floor(fx).astype(int); j=np.floor(fy).astype(int)
    a=(fx-i).astype(np.float32); b=(fy-j).astype(np.float32)
    i0=i%res; j0i=j%res; i1=(i+1)%res; j1=(j+1)%res
    return g[j0i,i0]*(1-a)*(1-b)+g[j0i,i1]*a*(1-b)+g[j1,i0]*(1-a)*b+g[j1,i1]*a*b
def fbm(x,y,res,seed,oct=4):
    o=np.zeros_like(x,dtype=np.float32); amp=1; tot=0
    for k in range(oct): o+=amp*noise(x,y,res*(2**k),seed+k*11); tot+=amp; amp*=.5
    return o/tot
fine=fbm(x,y,64,99,3)
h=np.clip(best_h,0,2)
# blend crevices to a low base
h=np.clip(h*0.9,0,1.3)
h=gaussian_filter(h,0.7,mode='wrap')
h+=.035*fine
h=np.clip(h,0,1.4)
# normal
dx=(np.roll(h,-1,axis=1)-np.roll(h,1,axis=1))*.5
dy=(np.roll(h,-1,axis=0)-np.roll(h,1,axis=0))*.5
str=11.0
nx=-dx*str; ny=dy*str; nz=np.ones_like(nx)
l=np.sqrt(nx*nx+ny*ny+nz*nz); nx/=l; ny/=l; nz/=l
normal=np.stack((nx*.5+.5,ny*.5+.5,nz*.5+.5),axis=2)
# albedo
shade=np.clip((h-.15)/.85,0,1)
base0=np.array([0.018,0.016,0.028]); base1=np.array([0.24,0.21,0.37])
alb=base0[None,None,:]*(1-shade[...,None])+base1[None,None,:]*shade[...,None]
m=fbm(x,y,3,333,4)
alb[...,0]+=.025*m; alb[...,1]+=.015*m; alb[...,2]+=.05*m
# add rim glints (curvature/dark) based on height high-frequency
alb=np.clip(alb,0,1)
rg=np.clip(.32+.46*(1-np.clip(h,0,1))+.12*fine,.16,.96)
Out=Path('/home/dormage/code/MMO3D2/_dragon_lair/texproto'); Out.mkdir(exist_ok=True)
Image.fromarray((np.clip(h/1.4,0,1)*255).astype(np.uint8),'L').save(Out/'scale2_height.png')
Image.fromarray((normal*255).astype(np.uint8),'RGB').save(Out/'scale2_normal.png')
Image.fromarray((np.clip(alb,0,1)**(1/2.2)*255).astype(np.uint8),'RGB').save(Out/'scale2_albedo.png')
Image.fromarray((rg*255).astype(np.uint8),'L').save(Out/'scale2_rough.png')
print('h',h.min(),h.max(),h.mean(),'frac covered', (best_h>0).mean())
