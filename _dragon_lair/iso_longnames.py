import sys,time
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair/pylibs'); sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair')
from remote_iso import HttpRangeFile
import pycdlib
f=HttpRangeFile('https://archive.org/download/sintel-dvd/Sintel_DATA.iso',blocksize=8*1024*1024)
iso=pycdlib.PyCdlib(); iso.open_fp(f)
print('RR',bool(iso.rock_ridge),'JOLIET',bool(iso.joliet_vd))
for method,kw in [('joliet',{'joliet_path':'/PRO/CHARS/TEXTURES'}),('rr',{'rr_path':'/PRO/CHARS/TEXTURES'})]:
    try:
        print('---',method)
        for dirpath,dirs,files in iso.walk(**kw):
            print('DIR',dirpath,'files',len(files))
            for fn in files:
                if any(k in fn.lower() for k in ['dragon','eye','tooth','teeth','tongue','mouth','wing','horn','scale','nail']):
                    print('FILE',fn)
            break
    except Exception as e: print('ERR',method,type(e).__name__,e)
