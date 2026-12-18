import sys,io,time,urllib.request
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair/pylibs')
sys.path.insert(0,'/home/dormage/code/MMO3D2/_dragon_lair')
from remote_iso import HttpRangeFile
import pycdlib
f=HttpRangeFile('https://archive.org/download/sintel-dvd/Sintel_DATA.iso', blocksize=16*1024*1024)
iso=pycdlib.PyCdlib(); iso.open_fp(f)
paths=['/PRO/CHARS/DRAGON_A.BLE;1','/PRO/CHARS/DRAGON_B.BLE;1','/PRO/CHARS/DRAGO000.BLE;1','/PRO/CHARS/DRAGO001.BLE;1',
'/PRO/CHARS/TEXTURES/DRAGON_A.PNG;1','/PRO/CHARS/TEXTURES/DRAGON_B.PNG;1','/PRO/CHARS/TEXTURES/DRAGON_W.PNG;1','/PRO/CHARS/TEXTURES/DRAGON_Z.PNG;1',
'/PRO/CHARS/SCULPT_D/DRAGON_A.BTX;1','/PRO/CHARS/SCULPT_D/DRAGON_B.BTX;1']
for p in paths:
    try:
        r=iso.get_record(iso_path=p)
        print('REC',p,'size',r.get_data_length(),'extent',r.extent_location())
    except Exception as e: print('ERR',p,type(e).__name__,e)
