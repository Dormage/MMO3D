"""Generate the Sobioor sand, old caravan tracks and temple inlay at 16 px/m."""
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
rng=np.random.default_rng(16)
n=2048
y,x=np.indices((n,n),dtype='f')/16
def noise(res):
    return np.asarray(Image.fromarray(rng.standard_normal((res,res)).astype('f')).resize((n,n),Image.Resampling.BICUBIC))
grain=noise(1024)*3+noise(190)*4+noise(24)*8+noise(8)*8
grain+=np.sin(y*12+x*3+noise(38)*3)*2
road=Image.new('L',(n,n))
d=ImageDraw.Draw(road)
for width,path in [(8,[(60,0),(60,66)]),(5,[(60,42),(44,43),(40,49),(10,49),(10,57)]),(5,[(56,61),(77,64),(105,59),(106,40)]),(4,[(60,31),(82,18)]),(2,[(60,62),(68,101)]),(1,[(58,64),(57,92)])]:
    d.line([(a*16,b*16) for a,b in path],255,width*16,joint="curve")
mask=np.asarray(road.filter(ImageFilter.GaussianBlur(12)))/255
mask=np.clip(mask+noise(100)*.1,0,1)
a=np.stack([204+grain-85*mask,136+grain-77*mask,81+grain*.8-40*mask],2)
im=Image.fromarray(np.uint8(np.clip(a,0,255)))
d=ImageDraw.Draw(im)
for cx,cy,w,h in [(33,84,28,30),(84,108,11,45),(77,10,14,9)]:
    for i in range(w):
        for j in range(h):
            u,v=int((cx-w/2+i)*16),int((cy-h/2+j)*16)
            if rng.random()<.14:continue
            t=int(rng.integers(-15,15))
            d.rectangle((u,v,u+15,v+15),(139+t,81+t,50+t))
            d.rectangle((u+1,v+1,u+15,v+15),(182+t,120+t,68+t))
for i in range(12000):
    u,v=rng.integers(n,size=2).tolist()
    d.line((u,v,u+int(rng.integers(1,6)),v),fill=(160,90,54) if i%2 else (237,172,99))
im.save("assets/worlds/sobioor/sand.png")
