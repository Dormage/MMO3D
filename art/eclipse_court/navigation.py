"""Half-metre server grid. Mirror the Blender wall centres and end piers in arena.py."""
from math import sin,cos
from pathlib import Path
import struct
def open_tile(i,j):
    x,z=abs(i*.5+.25),abs(j*.5+.25)
    if max(x,z)>24.5 or x+z>42.6 or (z>23 and x<5.7):return False
    if (z>22.8 and abs(x-10.8)<1.2) or (x>22.8 and abs(z-8)<1.2):return False
    if abs(z-13)<1.15 and x<4.85:return False
    u,v=x-13,z-6
    return abs(u*sin(.56)+v*cos(.56))>4.6 or abs(u*cos(.56)-v*sin(.56))>1.15
tiles={(i,j):0 for i in range(-50,50) for j in range(-50,50) if open_tile(i,j)}
tiles.update((p,k) for k,p in enumerate(tiles))
path=Path(__file__).resolve().parents[2]/'server/maps/arena.nav'
with path.open('wb') as f:
    f.write(struct.pack('>ii5s6i',0x4e415631,5,b'arena',500,250,250,0,0,len(tiles)))
    for i,j in tiles:
        f.write(struct.pack('>7i',i,j,0,*(tiles.get(p,-1) for p in [(i+1,j),(i-1,j),(i,j+1),(i,j-1)])))
    f.write(bytes(4))
