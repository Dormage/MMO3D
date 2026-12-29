"""Tileable stone for the arena. python3 art/eclipse_court/textures.py
court_stone.png: R mottling and grain, G cracks and pits, B broad stains. court_stone_n.png: normals."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
N=1024
rng=np.random.default_rng(67)
fy,fx=np.meshgrid(np.fft.fftfreq(N)*N,np.fft.fftfreq(N)*N,indexing='ij')
freq=np.hypot(fx,fy);freq[0,0]=1
def noise(low,high,power):
    f=np.fft.fft2(rng.standard_normal((N,N)))*freq**-power*(freq>=low)*np.exp(-(freq/high)**2)
    v=np.fft.ifft2(f).real
    return v/v.std()
def unit(v,k=2.2):return np.clip(.5+v/(2*k),0,1)
broad=noise(1,12,1.1)
mottle=noise(3,90,1.25)
grain=noise(60,420,.35)
# Cracks follow the borders of warped cells, and fade in and out along their length
y,x=np.mgrid[0:N,0:N].astype(float)
wx=x+noise(2,60,1.5)*17;wy=y+noise(2,60,1.5)*17
pts=rng.random((15,2))*N
tiled=np.concatenate([pts+[a*N,b*N] for a in (-1,0,1) for b in (-1,0,1)])
d,_=cKDTree(tiled).query(np.stack([wy%N,wx%N],-1),k=2)
gap=d[...,1]-d[...,0]
crack=np.exp(-(gap/3.6)**2)*np.clip(noise(1,9,1)*.9+.1,0,1)
pits=np.clip((noise(24,110,.4)-2.05)*1.5,0,1)
height=mottle*.34+grain*.17-crack*3.1-pits*1.7+np.minimum(gap,26)/26*.35
def slope(axis):return (np.roll(height,-1,axis)-np.roll(height,1,axis))
n=np.stack([-slope(1)*1.05,slope(0)*1.05,np.ones((N,N))],-1)
n/=np.linalg.norm(n,axis=-1,keepdims=True)
out=Path(__file__).resolve().parents[2]/'assets/worlds/arena'
out.mkdir(exist_ok=True)
def save(a,name):Image.fromarray((np.clip(a,0,1)*255).round().astype('uint8')).save(out/name)
save(np.stack([unit(mottle*.8+grain*.5),np.clip(crack+pits*.75,0,1),unit(broad)],-1),'court_stone.png')
save(n*.5+.5,'court_stone_n.png')
