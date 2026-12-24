import re,yaml
from pathlib import Path
J=Path('/home/vake/Projects/MMO'); R=Path('/home/vake/Projects/MMO3D/backend_v2')
EFF=J/'server/src/main/java/com/example/mmo/game/combat/effects/effects'
reg=(R/'src/game/combat/effects/registry.rs').read_text()
entries={k:(m,st) for k,m,st in re.findall(r'\("([^"]+)", &crate::game::combat::effects::([a-z0-9_]+)::([A-Z_]+)\)',reg)}
def block(text,start):
    i=text.index('{',start); depth=0
    for j in range(i,len(text)):
        if text[j]=='{': depth+=1
        elif text[j]=='}':
            depth-=1
            if depth==0: return text[i+1:j]
    return ''
def impl_text(key):
    mod,st=entries[key]; rt=(R/f'src/game/combat/effects/{mod}.rs').read_text()
    m=re.search(r'pub static '+re.escape(st)+r'\s*:\s*(\w+)\s*=',rt)
    if not m: return rt,mod,st
    ty=m.group(1)
    m=re.search(r'impl EffectBehavior for '+re.escape(ty)+r'\s*\{',rt)
    if not m: return rt,mod,st
    return block(rt,m.start()),mod,st
def yaml_rows():
    return {r['id']:r for r in yaml.safe_load((J/'content/effects.yml').read_text())['effects']}
def inv():
    out={}
    for line in Path('/home/vake/Projects/MMO3D/.tmp_effect_inventory.txt').read_text().splitlines():
        m=re.match(r'([^ ]+) => (\w+) \[([^]]*)\]',line)
        if m: out[m.group(1)]=m.group(2)
    return out
def jtext(name):
    p=EFF/f'{name}.java'; return p.read_text() if p.exists() else ''
