#!/usr/bin/env python3
"""Copy the files the server reads into OUT: python3 deploy/stage.py OUT

The scenes and models are only there because the server hashes them at startup to
check that its navigation maps are current. Build the release binary first."""
import pathlib,re,shutil,subprocess,sys

root=pathlib.Path(__file__).resolve().parent.parent; out=pathlib.Path(sys.argv[1]).resolve()
assert root not in out.parents and out!=root,'OUT must be outside the repository'
source=(root/'backend_v2/src/game/services/bootstrap.rs').read_text()
want=set(re.findall(r'"((?:scripts|assets|tools|data)/[\w./]+|player\.tscn)"',source[:source.index('sha.update(&buffer')]))
for scene in root.glob('scenes/region_*.tscn'):
    want.add(str(scene.relative_to(root)))
    want|={m[:m.rindex('.glb')+4] for m in re.findall(r'res://([^"]*\.glb[^"]*)"',scene.read_text())}
want|={'data/client_version.json','data/item_rules.json'}
folders=['data','backend_v2/data','backend_v2/world-edits','backend_v2/admin','backend_v2/maps','voice_source','assets/audio/quests','assets/ui/equipment']
tracked=subprocess.run(['git','ls-files','-z',*folders],cwd=root,capture_output=True,text=True,check=True).stdout.split('\0')
want|={f for f in tracked if f and not f.endswith('.import') and (root/f).is_file()}
want|={str(p.relative_to(root)) for p in root.glob('backend_v2/maps/*') if p.is_file()}
want|={str(p.relative_to(root)) for p in [*root.glob('assets/world_map/*.jpg'),*root.glob('assets/ui/equipment/*.png'),*root.glob('backend_v2/admin/**/*')] if p.is_file()} # the panel, with its map pictures
for name in sorted(want):
    (out/name).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(root/name,out/name)
(out/'bin').mkdir(exist_ok=True); shutil.copy2(root/'backend_v2/target/release/backend_v2',out/'bin/mmobpg-server')
print(len(want),'files staged in',out)
