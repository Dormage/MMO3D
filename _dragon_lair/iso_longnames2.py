import sys,time
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair/pylibs'); sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair')
from remote_iso import HttpRangeFile
import pycdlib
f=HttpRangeFile('https://archive.org/download/sintel-dvd/Sintel_DATA.iso',blocksize=8*1024*1024)
iso=pycdlib.PyCdlib(); iso.open_fp(f)
print('RR',bool(iso.rock_ridge),'JOLIET',bool(iso.joliet_vd))
seen=0
for dirpath,dirs,files in iso.walk(rr_path='/'):
    print('DIR',dirpath,'ndirs',len(dirs),'nfiles',len(files))
    if any(k in dirpath.lower() for k in ['chars','textures']) or dirpath.count('/')<2:
        for fn in files:
            if any(k in fn.lower() for k in ['dragon','eye','tooth','teeth','tongue','mouth','wing','horn','scale','nail','adult']):
                print('FILE',fn)
    seen+=1
    if seen>200: break
