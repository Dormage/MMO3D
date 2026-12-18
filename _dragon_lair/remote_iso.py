import sys, io, time, urllib.request, os
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair/pylibs')
import pycdlib

class HttpRangeFile(io.BufferedIOBase):
    def __init__(self,url,blocksize=16*1024*1024):
        self.url=url; self.blocksize=blocksize; self.pos=0; self.cache={}; self.closed=False
        req=urllib.request.Request(url,method='HEAD',headers={'User-Agent':'Mozilla/5.0'})
        r=urllib.request.urlopen(req,timeout=60)
        self.size=int(r.headers['Content-Length'])
        self.mode='rb'
        print('REMOTE',url,'size',self.size,flush=True)
    def readable(self): return True
    def seekable(self): return True
    def writable(self): return False
    def tell(self): return self.pos
    def seek(self,offset,whence=0):
        if whence==0: self.pos=offset
        elif whence==1: self.pos+=offset
        elif whence==2: self.pos=self.size+offset
        else: raise ValueError('bad whence')
        if self.pos<0: self.pos=0
        return self.pos
    def _fetch_block(self,idx):
        start=idx*self.blocksize; end=min(start+self.blocksize,self.size)-1
        if end<start: return b''
        req=urllib.request.Request(self.url,headers={'User-Agent':'Mozilla/5.0','Range':f'bytes={start}-{end}'})
        t=time.time(); r=urllib.request.urlopen(req,timeout=180); data=r.read()
        if r.status!=206:
            data=data[start:end+1]
        self.cache[idx]=data
        print('FETCH block',idx,'bytes',len(data),'time',round(time.time()-t,1),'status',r.status,flush=True)
        return data
    def read(self,size=-1):
        if size is None or size<0: size=self.size-self.pos
        end=min(self.pos+size,self.size)
        out=bytearray()
        while self.pos<end:
            idx=self.pos//self.blocksize; off=self.pos-idx*self.blocksize
            blk=self.cache.get(idx)
            if blk is None: blk=self._fetch_block(idx)
            n=min(end-self.pos,len(blk)-off)
            out += blk[off:off+n]; self.pos+=n
        return bytes(out)
    def readinto(self,b):
        data=self.read(len(b)); b[:len(data)]=data; return len(data)
    def close(self):
        self.closed=True
    @property
    def closed(self): return self._closed
    @closed.setter
    def closed(self,v): self._closed=v

def list_iso(url):
    f=HttpRangeFile(url)
    iso=pycdlib.PyCdlib()
    t=time.time(); iso.open_fp(f); print('OPENED in',round(time.time()-t,1),flush=True)
    try:
        root=iso.list_dir(iso_path='/')
        print('ROOT entries',len(root),flush=True)
        for n in root[:200]: print(' ',repr(n))
    except Exception as e:
        print('list root err',e)
    # walk to find blend/dragon names, print directories up to depth 4
    try:
        for dirpath, dirnames, filenames in iso.walk(iso_path='/'):
            if dirpath.count('/')<=4:
                print('DIR',dirpath,'ndirs',len(dirnames),'nfiles',len(filenames))
                for fn in filenames: print('  FILE',fn)
            for fn in filenames:
                if any(k in fn.lower() for k in ['dragon','scale','blend','.zip','.tar']):
                    print('HIT',dirpath,fn)
    except Exception as e:
        print('walk err',type(e).__name__,e)
    iso.close()

if __name__=='__main__':
    list_iso(sys.argv[1])
