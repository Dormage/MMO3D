import sys,os,time
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair/pylibs'); sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair')
from remote_iso import HttpRangeFile
import pycdlib
out='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/textures'; os.makedirs(out,exist_ok=True)
f=HttpRangeFile('https://archive.org/download/sintel-dvd/Sintel_DATA.iso',blocksize=4*1024*1024)
iso=pycdlib.PyCdlib(); iso.open_fp(f)
names=['dragon_adult_body_diff.png','dragon_adult_head_diff.png','dragon_adult_wings_diff.png','dragon_adult_wings_sss.png','dragon_adult_eye_diff.png','dragon_adult_scar.png','dragon_adult_chest_scar.png','dragon_adult_chest_scar-1.png','dragon_adult_chest_scar-2.png','dragon_adult_chest_scar-3.png','dragon_adult_chest_scar-4.png','dragon_adult_wings_bloody_diff.png','sintel_teeth_diff.png']
for name in names:
    path='/pro/chars/textures/'+name; dest=os.path.join(out,name)
    t=time.time()
    try:
        r=iso.get_record(rr_path=path)
        print('EXTRACT',name,'size',r.get_data_length(),flush=True)
        iso.get_file_from_iso(dest,rr_path=path)
        print('DONE',name,'time',round(time.time()-t,1),flush=True)
    except Exception as e: print('FAIL',name,type(e).__name__,e,flush=True)
