import os,sys,time
import numpy as np, cv2
import onnxruntime as ort

MODEL='_dragon_lair/models/realesrgan-x4.onnx'
TILE=64; PAD=32; STRIDE=32; SCALE=4

def window2d(n):
    # raised cosine window, 0 at edges, 1 at center
    w = 0.5 - 0.5*np.cos(2*np.pi*(np.arange(n)+0.5)/n)
    return (w[:,None]*w[None,:]).astype(np.float32)

def load_rgb(path):
    img=cv2.imread(path,cv2.IMREAD_COLOR)
    if img is None: raise FileNotFoundError(path)
    return cv2.cvtColor(img,cv2.COLOR_BGR2RGB)

def save_rgb(path,img):
    cv2.imwrite(path,cv2.cvtColor(np.clip(img,0,1),cv2.COLOR_RGB2BGR)*255 if False else cv2.cvtColor((np.clip(img,0,1)*255).astype(np.uint8),cv2.COLOR_RGB2BGR))

def upscale_rgb(img, sess, tile=TILE, pad=PAD, stride=STRIDE, scale=SCALE, padmode='reflect'):
    H,W=img.shape[:2]
    xpad=np.pad(img,((pad,pad),(pad,pad),(0,0)),mode=padmode).astype(np.float32)/255.0
    Hp,Wp=xpad.shape[:2]
    out_h=(Hp-tile)*scale+tile*scale
    # positions: 0, stride, ... up to Hp-tile
    ys=list(range(0,Hp-tile+1,stride)); xs=list(range(0,Wp-tile+1,stride))
    if ys[-1]!=Hp-tile: ys.append(Hp-tile)
    if xs[-1]!=Wp-tile: xs.append(Wp-tile)
    acc=np.zeros((Hp*scale, Wp*scale, 3),dtype=np.float32)
    wsum=np.zeros((Hp*scale, Wp*scale),dtype=np.float32)
    win=window2d(tile*scale)
    n=0
    for y in ys:
        for x in xs:
            patch=xpad[y:y+tile, x:x+tile]
            inp=np.transpose(patch*2.0-1.0,(2,0,1))[None].astype(np.float32)
            out=sess.run(None,{sess.get_inputs()[0].name:inp})[0]
            out=np.transpose(out[0],(1,2,0)).astype(np.float32)  # [0,1]
            oy=y*scale; ox=x*scale
            acc[oy:oy+tile*scale, ox:ox+tile*scale] += out*win[...,None]
            wsum[oy:oy+tile*scale, ox:ox+tile*scale] += win
            n+=1
    acc/=np.maximum(wsum[...,None],1e-6)
    # remove padding
    out=acc[pad*scale:pad*scale+H*scale, pad*scale:pad*scale+W*scale]
    print('  tiles',n,'out',out.shape,'minmax',round(float(out.min()),2),round(float(out.max()),2),flush=True)
    return np.clip(out,0,1)

def main():
    names=sys.argv[1:] or ['scales']
    sess=ort.InferenceSession(MODEL,providers=['CPUExecutionProvider'])
    for name in names:
        src=f'_dragon_lair/shadow_dragon/extracted/{name}.jpg'
        dst=f'_dragon_lair/shadow_dragon/extracted/{name}_x4.png'
        t=time.time(); img=load_rgb(src); print('UPSCALE',name,img.shape,flush=True)
        out=upscale_rgb(img,sess,padmode='reflect' if name=='eyeViolet' else 'wrap')
        save_rgb(dst,out)
        print('DONE',name,'time',round(time.time()-t,1),'bytes',os.path.getsize(dst),flush=True)

if __name__=='__main__': main()
