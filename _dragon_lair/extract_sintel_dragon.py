import sys,time,os
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair/pylibs')
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair')
from remote_iso import HttpRangeFile
import pycdlib
out='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon'
os.makedirs(out,exist_ok=True)
f=HttpRangeFile('https://archive.org/download/sintel-dvd/Sintel_DATA.iso', blocksize=4*1024*1024)
iso=pycdlib.PyCdlib(); iso.open_fp(f)
files={
'/PRO/CHARS/DRAGON_A.BLE;1':'DRAGON_A.blend',
'/PRO/CHARS/DRAGON_B.BLE;1':'DRAGON_B.blend',
'/PRO/CHARS/DRAGO000.BLE;1':'DRAGO000.blend',
'/PRO/CHARS/DRAGO001.BLE;1':'DRAGO001.blend',
'/PRO/CHARS/TEXTURES/DRAGON_A.PNG;1':'DRAGON_A.png',
'/PRO/CHARS/TEXTURES/DRAGON_B.PNG;1':'DRAGON_B.png',
'/PRO/CHARS/TEXTURES/DRAGON_W.PNG;1':'DRAGON_W.png',
'/PRO/CHARS/TEXTURES/DRAGON_Z.PNG;1':'DRAGON_Z.png',
}
for iso_path,name in files.items():
    dest=os.path.join(out,name)
    t=time.time()
    try:
        r=iso.get_record(iso_path=iso_path)
        print('EXTRACT',iso_path,'size',r.get_data_length(),name,flush=True)
        iso.get_file_from_iso(dest, iso_path=iso_path)
        print('DONE',name,'time',round(time.time()-t,1),'bytes',os.path.getsize(dest),flush=True)
    except Exception as e:
        print('FAIL',iso_path,type(e).__name__,e,flush=True)
