import re,yaml
from pathlib import Path
J=Path('/home/vake/Projects/MMO'); R=Path('/home/vake/Projects/MMO3D/backend_v2')
EFF=J/'server/src/main/java/com/example/mmo/game/combat/effects/effects'
inv={}
for line in Path('/home/vake/Projects/MMO3D/.tmp_effect_inventory.txt').read_text().splitlines():
    m=re.match(r'([^ ]+) => (\w+) \[([^]]*)\]',line)
    if m: inv[m.group(1)]=m.group(2)
reg=(R/'src/game/combat/effects/registry.rs').read_text()
modmap={k:m for k,m in re.findall(r'\("([^"]+)", &crate::game::combat::effects::([a-z0-9_]+)::[A-Z_]+\)',reg)}
def jtext(name):
    path=EFF/f'{name}.java'
    return path.read_text() if path.exists() else ''
def consts(txt):
    vals={}
    for n,v in re.findall(r'(?:static final int|private static final int|public static final int) (\w+)\s*=\s*\{?([^;{}]+)',txt):
        if re.fullmatch(r'-?\d+',v.strip()): vals[n]=int(v.strip())
    return vals
def eval_expr(e,txt):
    e=e.strip()
    e=re.sub(r'\(int\)\s*','',e)
    m=re.fullmatch(r'\(?\s*(-?\d+)\s*\)?',e)
    if m: return int(m.group(1))
    vals=consts(txt)
    for k,v in sorted(vals.items(),key=lambda x:-len(x[0])): e=re.sub(r'\b'+k+r'\b',str(v),e)
    if re.fullmatch(r'-?\d+',e): return int(e)
    return e
rows=[]
for key,cls in sorted(inv.items()):
    jt=jtext(cls)
    if not jt: continue
    vals=[]
    for k,e in re.findall(r'setValue\("([^"]+)",\s*([^;]+)\);',jt):
        vals.append((k,eval_expr(e,jt)))
    if not vals: continue
    mod=modmap.get(key,key)
    rt=(R/f'src/game/combat/effects/{mod}.rs').read_text()
    # Rust default_values pairs
    pairs={}
    for m in re.finditer(r'\("([^"]+)",\s*(-?[\d_]+)\)',rt): pairs[m.group(1)]=int(m.group(2).replace('_',''))
    # all integer literals
    nums=set(int(x.replace('_','')) for x in re.findall(r'(?<![\w.])-?\d[\d_]*',rt))
    bad=[]
    for k,v in vals:
        if k in pairs:
            if pairs[k]!=v: bad.append(f'{k}: java={v} rust={pairs[k]}')
        elif isinstance(v,int) and v not in nums:
            bad.append(f'{k}: java={v} rust missing')
        elif not isinstance(v,int):
            bad.append(f'{k}: javaexpr={v}')
    if bad:
        rows.append(f'{key} [{cls}->{mod}]: '+'; '.join(bad)+f' | java={vals}')
print('\n'.join(rows))
print('ISSUES',len(rows))
