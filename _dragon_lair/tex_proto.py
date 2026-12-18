import numpy as np
from PIL import Image
from pathlib import Path
from scipy.ndimage import gaussian_filter
rng=np.random.default_rng(7)
N=1024
y,x=np.mgrid[0:N,0:N]/N

def noise(x,y,res,seed):
    r=np.random.default_rng(seed)
    g=r.normal(size=(res,res)).astype(np.float32)
    fx=x*res; fy=y*res
    i=np.floor(fx).astype(int); j=np.floor(fy).astype(int)
    a=(fx-i).astype(np.float32); b=(fy-j).astype(np.float32)
    i0=i%res; j0=j%res; i1=(i+1)%res; j1=(j+1)%res
    v=(g[j0,i0]*(1-a)*(1-b)+g[j0,i1]*a*(1-b)+g[j1,i0]*(1-a)*b+g[j1,i1]*a*b)
    return v

def fbm(x,y,res,seed,octaves=4):
    out=np.zeros_like(x,dtype=np.float32); amp=1; total=0
    for o in range(octaves):
        out+=amp*noise(x,y,res*(2**o),seed+o*7)
        total+=amp; amp*=.5
    return out/total
f=fbm(x,y,6,77,4)
u=x*16; w=y*20
q=(u+.5*(w.astype(int)%2))%1-.5
d=(w-.85*q*q)%1
v=np.clip(.66+.10*f+.22*d-.30*np.exp(-d*18)+.16*np.exp((d-1)*22),.08,1.)
# height detail
fine=fbm(x,y,48,111,3)
h=np.clip(v+.04*fine,.0,1.2)
# blur slightly / bevel
hb=gaussian_filter(h,0.6,mode='wrap')
# normals from height (y down => ny=+dh/dy)
dx=(np.roll(hb,-1,axis=1)-np.roll(hb,1,axis=1))*.5
dy=(np.roll(hb,-1,axis=0)-np.roll(hb,1,axis=0))*.5
strength=8.0
nx=-dx*strength; ny=dy*strength; nz=np.ones_like(nx)
l=np.sqrt(nx*nx+ny*ny+nz*nz); nx/=l; ny/=l; nz/=l
normal=np.stack((nx*.5+.5,ny*.5+.5,nz*.5+.5),axis=2)
# albedo draft
# color ramp dark blue-violet -> lighter
base0=np.array([0.022,0.018,0.033]); base1=np.array([0.20,0.17,0.32])
shade=np.clip((hb-.12)/.8,0,1)
alb=base0[None,None,:]*(1-shade[...,None])+base1[None,None,:]*shade[...,None]
# add mottled hue variation
m=fbm(x,y,3,333,4)
alb[...,0]+=.025*m; alb[...,1]+=.016*m; alb[...,2]+=.045*m
alb=np.clip(alb,0,1)
# roughness
rg=np.clip(.38+.42*(1-hb)+.1*fine,.18,.95)
Out=Path('/home/dormage/code/MMO3D2/_dragon_lair/texproto'); Out.mkdir(exist_ok=True)
Image.fromarray((np.clip(h,0,1)*255).astype(np.uint8),'L').save(Out/'scale_height.png')
Image.fromarray((np.clip(normal,0,1)*255).astype(np.uint8),'RGB').save(Out/'scale_normal.png')
Image.fromarray((np.clip(alb,0,1)**(1/2.2)*255).astype(np.uint8),'RGB').save(Out/'scale_albedo.png')
Image.fromarray((np.clip(rg,0,1)*255).astype(np.uint8),'L').save(Out/'scale_rough.png')
print('saved',h.min(),h.max(),hb.mean())
