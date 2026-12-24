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

import re
inv_map=inv()
def consts(txt):
    vals={}
    for n,v in re.findall(r'static final int (\w+)\s*=\s*([^;]+);',txt):
        v=v.strip()
        if re.fullmatch(r'-?\d+',v): vals[n]=int(v)
    return vals
def eval_int(expr,txt):
    expr=expr.strip().replace('Math.max(1, ','').replace('Integer.MAX_VALUE','2147483647')
    vals=consts(txt)
    for k,v in vals.items(): expr=re.sub(r'\\b'+k+r'\\b',str(v),expr)
    if re.fullmatch(r'-?\d+',expr): return int(expr)
    return None
def norm_enum(v):
    return (v or '').replace('_','').lower()
issues=[]
for key,row in yaml_rows().items():
    txt,mod,st=impl_text(key)
    cls=inv_map.get(key); jt=jtext(cls) if cls else ''
    def jfind(pat,default=None):
        m=re.search(pat,jt); return m.group(1).strip() if m else default
    jtrig=jfind(r'getConsumeTrigger\(\)\s*\{\s*return ConsumeTrigger\.(\w+)')
    jpol=jfind(r'getStackPolicy\(\)\s*\{\s*return StackPolicy\.(\w+)')
    jmax=jfind(r'getMaxStacks\(\)\s*\{\s*return ([^;]+);')
    jshield=bool(re.search(r'isDamageShield\(\)\s*\{\s*return true',jt))
    inh='AbsorptionShieldEffect' in ''.join(l for l in Path('/home/vake/Projects/MMO3D/.tmp_effect_inventory.txt').read_text().splitlines() if l.startswith(key+' => '))
    if inh:
        jshield=True
        if not jpol: jpol='ADD_STACK'
        if not jmax: jmax='1000'
    def rfind(fn):
        m=re.search(r'fn '+fn+r'\(&self\)[^{]*\{\s*([^\n]+)',txt)
        return m.group(1).strip() if m else None
    rr=rfind('consume_trigger'); rtrig=None
    if rr and (m:=re.search(r'ConsumeTrigger::(\w+)',rr)): rtrig=m.group(1)
    rr=rfind('stack_policy'); rpol=None
    if rr and (m:=re.search(r'StackPolicy::(\w+)',rr)): rpol=m.group(1)
    rr=rfind('max_stacks'); rmax=None
    if rr and (m:=re.search(r'(-?[\d_]+)',rr)): rmax=int(m.group(1).replace('_',''))
    rshield=bool(re.search(r'fn is_shield\(&self\)[^{]*\{\s*true',txt))
    problems=[]
    if jtrig and norm_enum(jtrig)!=norm_enum(rtrig): problems.append(f'trigger java={jtrig} rust={rtrig}')
    if not jtrig and rtrig and norm_enum(rtrig)!='none': problems.append(f'trigger extra rust={rtrig}')
    if jpol and norm_enum(jpol)!=norm_enum(rpol): problems.append(f'policy java={jpol} rust={rpol}')
    if jmax and jmax.strip()!='0':
        jm=eval_int(jmax,jt); rm=rmax or 0
        if jm is not None and rm!=jm: problems.append(f'max java={jm} rust={rm}')
    if jshield and not rshield: problems.append('missing shield')
    if rshield and not jshield: problems.append('extra shield')
    if problems: issues.append(f'{key} [{mod}:{st}]: '+'; '.join(problems))
print('\n'.join(issues)); print('ISSUES',len(issues))
