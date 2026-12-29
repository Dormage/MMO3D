#!/usr/bin/env python3
"""Build the clients under a new version number, with an update for the ones players have.

    python3 tools/release_clients.py [--oldest N]

--oldest N turns away clients below version N. Use it when the server no longer
works with them. Afterwards run deploy/push.sh.

An update is the difference to the last release, and the game loads all updates since
the installed version in order. Windows and Linux share them. When Godot, project.godot
or scripts/updater.gd changed, the game also puts the update into the installed files.
Everything is kept in build/releases."""
import argparse,base64,gzip,hashlib,json,os,pathlib,shutil,struct,subprocess,sys

root=pathlib.Path(__file__).resolve().parent.parent
store=root/'build/releases'; feed=store/'updates'; last_pack=store/'last.pck'; record=store/'last.json'
version=root/'data/client_version.json'
key=pathlib.Path(os.environ.get('UPDATE_KEY','~/.config/mmobpg/update-key.pem')).expanduser()
godot=os.environ.get('GODOT',str(pathlib.Path('~/Downloads/Godot_v4.7.2-stable_linux.x86_64').expanduser()))
LIMIT=700_000_000  # Bytes of updates to keep online. The server is small.

def files(pack):
    """Path to checksum of everything in a Godot pack. None marks a removal."""
    with open(pack,'rb') as f:
        magic,form,_,_,_,flags,base=struct.unpack('<4sIIIIIQ',f.read(32))
        assert magic==b'GDPC' and form in (2,3,4),f'{pack}: unknown pack format {form}'
        f.seek(struct.unpack('<Q',f.read(8))[0] if form>2 else 32+64)
        found={}
        for _ in range(struct.unpack('<I',f.read(4))[0]):
            path=f.read(struct.unpack('<I',f.read(4))[0]).rstrip(b'\0').decode()
            _,_,md5,flag=struct.unpack('<QQ16sI',f.read(36))
            found[path.removeprefix('res://')]=None if flag&2 else md5
        return found

def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

# The programs, by the name Godot gives the system.
PROGRAMS={'Linux':root/'build/linux/MMOBPG/MMOBPG.x86_64','Windows':root/'build/windows/MMOBPG/MMOBPG.exe'}
# What the game reads before it loads any update.
EARLY='project.binary','scripts/updater.gdc','scripts/updater.gd.remap'

args=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
args.add_argument('--oldest',type=int)
oldest=args.parse_args().oldest
if not key.is_file(): sys.exit(f'Missing {key}. Players only accept updates signed with it.')
if subprocess.run([sys.executable,'tools/build_minimaps.py','--check'],cwd=root).returncode:
    sys.exit('Run tools/build_minimaps.py and commit data/minimaps.json first.')
feed.mkdir(parents=True,exist_ok=True)
last=json.loads(record.read_text()) if record.exists() and last_pack.exists() else None
before=version.read_text(); now=json.loads(before)
now['build']=last['build']+1 if last else now['build']
if oldest is not None:
    if oldest>now['build']: sys.exit(f'--oldest cannot be above the new version {now["build"]}')
    now['oldest']=oldest
version.write_text(json.dumps(now)+'\n')
patch=feed/f'{now["build"]}.pck'
try:
    env=dict(os.environ,GODOT=godot)
    for system in 'linux','windows': subprocess.run(['bash',f'tools/build_{system}.sh'],cwd=root,env=env,check=True)
    pack=root/'build/linux/MMOBPG/MMOBPG.pck'
    full=files(pack)
    if full!=files(root/'build/windows/MMOBPG/MMOBPG.pck'): sys.exit('The files changed between the two builds. Run this again.')
    programs=dict(last['programs']) if last else {}
    changed=[name for name,path in PROGRAMS.items() if programs.get(name,{}).get('sha256')!=sha(path)]
    if last:
        before_files=files(last_pack)
        early=bool(changed) or any(before_files.get(name)!=full.get(name) for name in EARLY)
        templates=root/'_runtime/xdg/godot/export_templates/4.7.2.stable'
        if templates.is_dir(): env.setdefault('XDG_DATA_HOME',str(root/'_runtime/xdg'))
        env.setdefault('XDG_CONFIG_HOME',str(root/'_runtime/godot-config'))
        subprocess.run([godot,'--headless','--path','.','--export-patch','Linux',patch,'--patches',last_pack],cwd=root,env=env,check=True)
        # Old game + update has to be exactly the new game.
        merged=before_files|files(patch)
        merged={name:md5 for name,md5 in merged.items() if md5}
        wrong=[name for name in merged.keys()|full.keys() if merged.get(name)!=full.get(name)]
        if wrong: sys.exit(f'The update does not add up to the new game ({len(wrong)} files, such as {wrong[0]}). Did files change during the build? Run this again.')
except BaseException:
    version.write_text(before); patch.unlink(missing_ok=True)
    raise
for name in changed:
    programs[name]={'sha256':sha(PROGRAMS[name])}
    if last:
        # Not .gz: web servers and browsers like to unpack those on the way.
        packed=feed/f'{now["build"]}-{name}.bin'
        packed.write_bytes(gzip.compress(PROGRAMS[name].read_bytes(),mtime=0))
        programs[name]|={'file':packed.name,'size':packed.stat().st_size,'packed':sha(packed)}
patches=[]
if last:
    patches=last['patches']+[{'build':now['build'],'size':patch.stat().st_size,'sha256':sha(patch),'program':early}]
    while sum(p['size'] for p in patches)>LIMIT and len(patches)>1: patches.pop(0)
# The oldest version these updates can bring up to date.
first=patches[0]['build']-1 if patches else now['build']
latest=json.dumps({'build':now['build'],'oldest':now['oldest'],'from':first,'patches':patches,'programs':programs})
signature=subprocess.run(['openssl','dgst','-sha256','-sign',key],input=latest.encode(),capture_output=True,check=True).stdout
(feed/'latest.json').write_text(json.dumps({'latest':latest,'signature':base64.b64encode(signature).decode()}))
for old in feed.glob('*.pck'):
    if int(old.stem) not in {p['build'] for p in patches}: old.unlink()
for old in feed.glob('*.bin'):
    if old.name not in {p.get('file') for p in programs.values()}: old.unlink()
shutil.copyfile(pack,store/'next.pck'); (store/'next.pck').replace(last_pack)
record.write_text(json.dumps({'build':now['build'],'programs':programs,'patches':patches}))
print(f'Version {now["build"]}, oldest admitted {now["oldest"]}.')
print(f'Update: {patches[-1]["size"]/1e6:.1f} MB, for version {first} and later.'+(' It changes the program.' if early else '') if patches else 'Players have to download the whole game for this one.')
