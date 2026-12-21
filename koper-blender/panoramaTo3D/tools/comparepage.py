"""Local comparison page for ground versions: photo vs each version, side by side or switched in place, with comments.

    uv run python -m tools.comparepage [--views views2] [--serve 8767]

Expects angled views rendered with
    tools.checkviews <version> --split --detail --views-model nw_street_ground --out out/ground_compare/<views>/<version>
and top-down renders (tools.renderarea --street 0 -> out/<version>/renders/top.png). The photos (and the camera of
the "mapped" panel) come from the first version's folder: views2 is rendered on the panorama poses corrected against
the lidar kerbs (models/data/poses); the old views folder (earlier poses) is left as it was. Writes
out/ground_compare/top/ (orthophoto and each version cut into the same tiles) and out/ground_compare/index.html with
data.json.
--serve starts a small server on 127.0.0.1 that serves the project and stores comments in
out/ground_compare/comments.json (Street View imagery: local only, never publish this page).
"""
from __future__ import annotations

import argparse
import importlib
import json
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
from scipy.ndimage import median_filter
from PIL import Image

from p3d.area import Area
from tools.common import ROOT, jobs
from tools.groundsheets import grid_overlay, ortho_tile

OUT = ROOT / "out" / "ground_compare"
MAPPED = "mapped"  # recognition layers drawn over the photo / orthophoto
LABELS = {"nw_street_ground": "current", "nw_street_ground_a": "A", "nw_street_ground_b": "B",
          "nw_street_ground_c": "C", "nw_street_ground_astra": "ASTRA"}
VERSIONS = ["nw_street_ground_b", "nw_street_ground_c"]
ASTRA = "nw_street_ground_astra"
VIEWS = "views2"  # angled views on the corrected panorama poses


def top_tiles(versions, model="nw_street_ground", tile=25.0, px=0.05):
    mod = importlib.import_module(f"models.{model}")
    area = Area(ROOT / mod.AREA)
    A0, A1, B0, B1 = mod.EXTENT
    full = {"ortho": Image.fromarray(ortho_tile(area, mod.FRAME, A0, A1, B0, B1, px=px))}
    for v in versions:
        full[v] = Image.open(ROOT / "out" / v / "renders" / "top.png").convert("RGB").resize(full["ortho"].size)
    from tools import layerdraw

    P = lambda pts: (np.array([((q[0] - A0) / px, (q[1] - B0) / px) for q in pts]), np.ones(len(pts), bool))
    full[MAPPED] = layerdraw.draw(full["ortho"].point(lambda x: int(x * 0.8)), P, layerdraw.load(), top=True)
    tiles = []
    for i, ta in enumerate(np.arange(A0, A1, tile)):
        for j, tb in enumerate(np.arange(B0, B1, tile)):
            name = f"T{j}{i}"
            a0, a1, b0, b1 = ta, min(ta + tile, A1), tb, min(tb + tile, B1)
            m = 3.0  # a little context round the tile
            box = [int((max(a0 - m, A0) - A0) / px), int((max(b0 - m, B0) - B0) / px),
                   int((min(a1 + m, A1) - A0) / px), int((min(b1 + m, B1) - B0) / px)]
            files = {}
            for k, im in full.items():
                d = OUT / "top" / k
                d.mkdir(parents=True, exist_ok=True)
                crop = grid_overlay(im.crop(box), max(a0 - m, A0), max(b0 - m, B0), px)
                crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS).save(d / f"{name}.jpg", quality=88)
                files[k] = f"top/{k}/{name}.jpg"
            tiles.append({"id": f"top_{name}", "tile": name, "kind": "top", "files": files})
    return tiles


def angled(versions, vdir=VIEWS):
    base = versions[0]
    idx = json.loads((OUT / vdir / base / "index.json").read_text())
    views = []
    for e in idx:
        files = {"photo": f"{vdir}/{base}/{e['photo']}"}
        for v in versions:
            if (OUT / vdir / v / e["model"]).exists():
                files[v] = f"{vdir}/{v}/{e['model']}"
        views.append({"id": e["name"], "tile": e["tile"], "kind": e["kind"], "pano": e["pano"], "files": files})
    mapped_views(base, idx, views, vdir=vdir)
    return views


def mapped_views(base, idx, views, model="nw_street_ground", vdir=VIEWS):
    """The recognition layers projected into every angled photo (outlines on the terrain, same camera: the shots of
    the photos' folder, i.e. the corrected panorama poses for views2)."""
    from tools import layerdraw
    from tools.contextviews import project_fn

    mod = importlib.import_module(f"models.{model}")
    area = Area(ROOT / mod.AREA)
    F, T = mod.FRAME, area.terrain
    shots = {s["name"]: s for s in json.loads((OUT / vdir / base / "shots.json").read_text())}
    from tools import groundsheets as gs

    cache = ROOT / "out" / model / "sheets" / "pano_align.json"
    layers = layerdraw.load()
    d = OUT / vdir / MAPPED
    d.mkdir(parents=True, exist_ok=True)
    global _MAP
    _MAP = (shots, F, T, layers, d, vdir, base)
    todo = [e for e in idx if e["name"] in shots]
    n = jobs()
    if n > 1:  # one view per worker (fork shares terrain and layers)
        import multiprocessing as mp
        with mp.get_context("fork").Pool(n) as pool:
            pool.map(_mapped_one, todo, chunksize=2)
    else:
        for e in todo:
            _mapped_one(e)
    for e, v in zip(idx, views):
        if e["name"] in shots:
            v["files"][MAPPED] = f"{vdir}/{MAPPED}/{e['name']}.jpg"


_MAP = None


def _mapped_one(e):
    """Draw the layers into one view's photo (see mapped_views)."""
    from tools import layerdraw
    from tools.contextviews import project_fn

    shots, F, T, layers, d, vdir, base = _MAP
    s = shots[e["name"]]
    eye = np.asarray(s["eye"], float)
    photo = Image.open(OUT / vdir / base / e["photo"]).convert("RGB")
    Pc = project_fn(eye, np.asarray(s["target"], float), s["fov_deg"], photo.width, photo.height)

    def P(pts):
        # no pano_align warp: poses are corrected against the lidar the layers are measured on (tools.posefit)
        ab = np.asarray([q[:2] for q in pts], float)
        xy = F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        z = T(xy)
        if len(xy) > 3:  # lines lie on steps: take the low side, smoothed along the line (no zigzag between levels)
            z = np.min([T(xy + o) for o in 0.35 * np.array([[1, 0], [-1, 0], [0, 1], [0, -1], [0, 0]])], axis=0)
            z = median_filter(z, size=min(9, len(z) | 1), mode="nearest")
        uv, ok = Pc(np.c_[xy, z + 0.03])
        return uv, ok & (np.linalg.norm(xy - eye[:2], axis=1) < 70)
    c = F.to_frame(eye)
    box = (c[0] - 70, c[0] + 70, c[1] - 70, c[1] + 70)
    layerdraw.draw(photo, P, layers, top=False, box=box).save(d / f"{e['name']}.jpg", quality=86)


def auto_comments(view_ids):
    """Comments from the automatic judges, shown next to the user's: the comparison judge's per-view scores and
    notes (verdict.md, "Scores per view") and the reviewer's defects of the current build (out/nw_street_ground/review.json).
    A note on a view that is not in this set goes to the first angled view of the same tile."""
    import re

    by_tile = {}
    for v in view_ids:
        by_tile.setdefault(v.split("_")[0], v)
    place = lambda vid: (vid, "") if vid in view_ids else (by_tile.get(vid.split("_")[0]), f"(from older view {vid}) ")
    out = []
    verdict = OUT / "verdict.md"
    if verdict.exists():
        for line in verdict.read_text().splitlines():
            m = re.match(r"\|\s*\[([^\]]+)\]\([^)]*\)\s*\|(.*)\|\s*$", line)
            if not m:
                continue
            cells = [c.strip() for c in m.group(2).split("|")]
            if len(cells) < 4:
                continue
            vid, pre = place(m.group(1))
            if not vid:
                continue
            notes = [n.strip() for n in cells[3].split(" · ")]
            for key, score, note in zip(("nw_street_ground", "nw_street_ground_a", "nw_street_ground_b"), cells[:3], notes + [""] * 3):
                out.append({"author": "judge", "view": vid, "target": key, "x": None, "y": None,
                            "text": f"{pre}score kerbs/layout/surface/markings {score}" + (f" — {note}" if note else "")})
    review = ROOT / "out" / "nw_street_ground" / "review.json"
    if review.exists():
        for v in json.loads(review.read_text()).get("views", []):
            f = v.get("file", "")
            m = re.search(r"(T\d\d_[A-Za-z0-9_-]{6}|V_[A-Za-z0-9_-]+)", f)
            if not m:
                continue
            vid, pre = place(m.group(1))
            if not vid:
                continue
            for d in v.get("defects", []):
                ab = f" at a,b {d['ab']}" if d.get("ab") else ""
                out.append({"author": "reviewer", "view": vid, "target": "nw_street_ground", "x": None, "y": None,
                            "text": f"{pre}[{d.get('category')}, severity {d.get('severity')}]{ab}: photo — {d.get('photo')}; model — {d.get('model')}. Cause: {d.get('cause')}"})
    # the mappers' answers to the user's comments (comment_answers in the recognition layers), as replies
    mine = {c["cid"]: c for c in json.loads((OUT / "comments.json").read_text())} if (OUT / "comments.json").exists() else {}
    for layer in ("kerbs", "surfaces", "markings", "furniture"):
        lp = ROOT / "models" / "data" / "layers" / f"{layer}.json"
        if not lp.exists():
            continue
        for ans in json.loads(lp.read_text()).get("comment_answers", []):
            c = mine.get(ans.get("cid"))
            if c:
                out.append({"author": f"mapper:{layer}", "view": c["view"], "target": MAPPED, "x": None, "y": None,
                            "reply_to": c["cid"], "text": ans.get("answer", "")})
    # the judge's verdicts on version C per user comment (judge_c*.json: cid, view, verdict, note), as replies.
    # The newest round wins: judge_c3.json replaces judge_c2.json's (and judge_c.json's) reply on the same comment.
    latest = {}
    for name in ("judge_c.json", "judge_c2.json", "judge_c3.json"):
        jc = OUT / name
        if jc.exists():
            for j in json.loads(jc.read_text()):
                latest[j.get("cid")] = j
    for cid, j in latest.items():
        c = mine.get(cid)
        if c:
            out.append({"author": "judge", "view": c["view"], "target": "nw_street_ground_c", "x": None, "y": None,
                        "reply_to": c["cid"], "text": f"C: {j.get('verdict')} — {j.get('note', '')}"})
    for i, c in enumerate(out):
        c["cid"] = f"auto{i}"
    (OUT / "auto_comments.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return len(out)


def build(versions, vdir=VIEWS):
    data = {"versions": [{"key": "photo", "label": "photo / ortho"}] + [{"key": v, "label": LABELS.get(v, v)} for v in versions]
            + [{"key": MAPPED, "label": "mapped (layers v2)"}],
            "labels": {**LABELS, MAPPED: "mapped (layers v2)"},  # comments may target versions no longer shown
            "views": angled(versions, vdir) + top_tiles(versions)}
    for v in data["views"]:
        if v["kind"] == "top":
            v["files"]["photo"] = v["files"].pop("ortho")
    (OUT / "data.json").write_text(json.dumps(data, indent=1))
    print(f"{auto_comments({v['id'] for v in data['views']})} judge/reviewer comments")
    (OUT / "index.html").write_text(PAGE)
    print(f"{len(data['views'])} views -> {OUT / 'index.html'}")


def all_comments():
    mine = OUT / "comments.json"
    auto = OUT / "auto_comments.json"
    return (json.loads(auto.read_text()) if auto.exists() else []) + (json.loads(mine.read_text()) if mine.exists() else [])


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/api/comments"):
            body = json.dumps(all_comments(), ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        if not self.path.startswith("/api/comments"):
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        p = OUT / "comments.json"
        items = json.loads(p.read_text()) if p.exists() else []
        if req.get("delete") is not None:
            items = [c for c in items if c.get("cid") != req["delete"]]
        else:
            req["cid"] = f"c{len(items)}_{int(datetime.now().timestamp())}"
            req["author"] = "you"
            req["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            items.append(req)
        p.write_text(json.dumps(items, indent=1, ensure_ascii=False))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(all_comments(), ensure_ascii=False).encode())


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ground compare</title>
<style>
:root{--bg:#14171b;--panel:#1d2127;--line:#2c323a;--text:#e6e9ee;--muted:#9aa3ad;--accent:#ffd23f;--pin:#ff4d6d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:13px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;display:flex;height:100vh;overflow:hidden}
#side{width:270px;border-right:1px solid var(--line);display:flex;flex-direction:column;background:var(--panel)}
#side header{padding:10px;border-bottom:1px solid var(--line)}#side h1{font-size:15px;margin:0 0 8px}
#side input,#side select{width:100%;background:#0f1215;color:var(--text);border:1px solid var(--line);border-radius:4px;padding:5px;margin-bottom:6px}
#list{overflow:auto;flex:1}#list div{padding:5px 10px;cursor:pointer;border-bottom:1px solid #22272e;display:flex;justify-content:space-between}
#list div:hover{background:#252b33}#list div.on{background:#33302a;color:var(--accent)}#list .n{color:var(--pin);font-size:11px}
#main{flex:1;display:flex;flex-direction:column;min-width:0}
#bar{display:flex;gap:6px;align-items:center;padding:8px 10px;border-bottom:1px solid var(--line);flex-wrap:wrap}
#bar button{background:#262b32;color:var(--text);border:1px solid var(--line);border-radius:4px;padding:5px 9px;cursor:pointer}
#bar button.on{background:var(--accent);color:#111;border-color:var(--accent)}#bar .sp{flex:1}#title{font-weight:600}
#stage{flex:1;overflow:hidden;position:relative;display:grid;gap:4px;padding:4px;background:#0b0d10}
.cell{position:relative;overflow:hidden;background:#000;cursor:crosshair}
.cell img{position:absolute;left:0;top:0;transform-origin:0 0;user-select:none;-webkit-user-drag:none}
.cell .lab{position:absolute;left:6px;top:6px;background:#000a;color:var(--accent);padding:2px 7px;border-radius:3px;font-weight:600;z-index:2}
.pin{position:absolute;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;background:var(--pin);color:#fff;font-size:11px;display:flex;align-items:center;justify-content:center;border:2px solid #fff;z-index:3;cursor:pointer}
#comments{height:190px;border-top:1px solid var(--line);display:flex;background:var(--panel)}
#clist{flex:1;overflow:auto;padding:6px 10px}#comments{height:230px}#clist .c{padding:4px 0;border-bottom:1px solid #2a2f36}#clist .c b{color:var(--pin)}
#clist .c .meta{color:var(--muted);font-size:11px}#clist .c .au{font-size:11px;font-weight:600;padding:0 5px;border-radius:3px;margin-right:4px}
#clist .c.r{margin-left:22px;border-bottom:none;padding:3px 0 0}#clist .c .st{font-size:11px;font-weight:600}.st.agree{color:#7ee07e}.st.disagree{color:#ff8a8a}
.au.you{background:#ff4d6d33;color:#ff8da1}.au.judge{background:#3fa7ff33;color:#8cc8ff}.au.reviewer{background:#9be56433;color:#bfe99a}.au.mapper{background:#ffd23f33;color:#ffe27a}#clist .c a{color:var(--muted);cursor:pointer;margin-left:8px}
#cform{width:360px;padding:8px;border-left:1px solid var(--line);display:flex;flex-direction:column;gap:6px}
#cform textarea{flex:1;background:#0f1215;color:var(--text);border:1px solid var(--line);border-radius:4px;padding:6px;resize:none}
#cform select,#cform button{background:#262b32;color:var(--text);border:1px solid var(--line);border-radius:4px;padding:5px}
.hint{color:var(--muted);font-size:11px}
</style></head><body>
<div id="side"><header><h1>Ground compare</h1>
<select id="kind"><option value="">all views</option><option value="view">angled views</option><option value="zoom">zoomed (kerbs)</option><option value="top">top-down tiles</option><option value="VIEWS">your Street View links</option></select>
<input id="filter" placeholder="filter: tile or pano (e.g. T13)">
<label class="hint"><input type="checkbox" id="showauto" checked style="width:auto"> show judge &amp; reviewer comments</label>
<div class="hint"><a href="verdict.md" target="_blank" style="color:#8cc8ff">verdict.md</a> · <a href="../nw_street_ground/review.md" target="_blank" style="color:#bfe99a">review.md</a></div></header><div id="list"></div></div>
<div id="main">
<div id="bar"><span id="title"></span><span class="sp"></span>
<button data-m="grid" class="on">side by side</button><button data-m="swap">switch in place</button>
<span id="swapbtns"></span><button id="reset">reset zoom</button><button id="prev">◀</button><button id="next">▶</button></div>
<div id="stage"></div>
<div id="comments"><div id="clist"></div>
<div id="cform"><div class="hint">Below are the judge's and reviewer's notes for this view: mark them agree / disagree or reply. Click an image to drop a pin for your own note, then write. Scroll to zoom, drag to pan (all panels move together). Number keys switch panels, ←/→ views, space flips photo/last.</div>
<div id="replying" class="hint"></div><select id="ctarget"></select><textarea id="ctext" placeholder="comment on this view…"></textarea><button id="csave">save comment</button></div></div>
</div>
<script>
let replyTo=null, D, views=[], cur=0, mode='grid', show='photo', last='photo', pin=null, comments=[], z={s:1,x:0,y:0};
const $=s=>document.querySelector(s);
async function load(){D=await (await fetch('data.json')).json();
  try{comments=await (await fetch('/api/comments')).json()}catch(e){comments=JSON.parse(localStorage.getItem('gc_comments')||'[]')}
  $('#ctarget').innerHTML='<option value="">whole view</option>'+D.versions.map(v=>`<option value="${v.key}">${v.label}</option>`).join('');
  $('#swapbtns').innerHTML=D.versions.map((v,i)=>`<button data-s="${v.key}">${i+1} ${v.label}</button>`).join('');
  document.querySelectorAll('#swapbtns button').forEach(b=>b.onclick=()=>{setShow(b.dataset.s)});
  const h=decodeURIComponent(location.hash.slice(1)); filt(); const k=views.findIndex(v=>v.id===h); go(k>=0?k:0)}
function filt(){const f=$('#filter').value.toLowerCase(), k=$('#kind').value;
  views=D.views.filter(v=>(!k||v.kind===k||v.tile===k)&&(!f||(v.id+' '+(v.pano||'')).toLowerCase().includes(f)));
  $('#list').innerHTML=views.map((v,i)=>{const n=comments.filter(c=>c.view===v.id&&(c.author||'you')==='you'&&!c.reply_to).length, a=$('#showauto').checked?comments.filter(c=>c.view===v.id&&c.author&&c.author!=='you').length:0;return `<div data-i="${i}"><span>${v.id}</span><span>${a?`<span class="hint">${a} </span>`:''}${n?`<span class="n">${n} ●</span>`:''}</span></div>`}).join('');
  document.querySelectorAll('#list div').forEach(d=>d.onclick=()=>go(+d.dataset.i))}
function go(i){if(!views.length)return;cur=(i+views.length)%views.length;z={s:1,x:0,y:0};pin=null;
  document.querySelectorAll('#list div').forEach((d,j)=>d.classList.toggle('on',j===cur));
  const el=document.querySelector(`#list div[data-i="${cur}"]`); if(el) el.scrollIntoView({block:'nearest'});
  history.replaceState(null,'','#'+views[cur].id); render()}
function setShow(k){if(k!==show){last=show;show=k}; if(mode!=='swap')setMode('swap'); else render()}
function setMode(m){mode=m;document.querySelectorAll('#bar [data-m]').forEach(b=>b.classList.toggle('on',b.dataset.m===m));render()}
function keys(v){return D.versions.map(x=>x.key).filter(k=>v.files[k])}
function render(){const v=views[cur]; $('#title').textContent=`${v.id}  ·  ${v.kind}${v.pano?'  ·  pano '+v.pano.slice(0,8):''}`;
  const ks=mode==='grid'?keys(v):[show].filter(k=>v.files[k]);
  document.querySelectorAll('#swapbtns button').forEach(b=>b.classList.toggle('on',mode==='swap'&&b.dataset.s===show));
  const st=$('#stage'), cols=Math.max(1,Math.ceil(Math.sqrt(ks.length)));
  st.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
  st.style.gridTemplateRows=`repeat(${Math.max(1,Math.ceil(ks.length/cols))},minmax(0,1fr))`;
  st.innerHTML=ks.map(k=>`<div class="cell" data-k="${k}"><span class="lab">${D.versions.find(x=>x.key===k).label}</span><img src="${v.files[k]}"></div>`).join('');
  st.querySelectorAll('.cell').forEach(c=>{const img=c.querySelector('img');img.onload=()=>{fit(c,img);apply()};
    c.onwheel=e=>{e.preventDefault();const r=c.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;
      const f=e.deltaY<0?1.15:1/1.15, ns=Math.min(12,Math.max(1,z.s*f)); z.x=mx-(mx-z.x)*ns/z.s; z.y=my-(my-z.y)*ns/z.s; z.s=ns; if(z.s===1){z.x=0;z.y=0} apply()};
    let drag=null; c.onmousedown=e=>{drag={x:e.clientX,y:e.clientY,zx:z.x,zy:z.y,moved:false}};
    c.onmousemove=e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true;z.x=drag.zx+dx;z.y=drag.zy+dy;apply()};
    c.onmouseup=e=>{if(drag&&!drag.moved){const p=toImg(c,e);pin={x:p.x,y:p.y,on:c.dataset.k};$('#ctarget').value=c.dataset.k==='photo'?'':c.dataset.k;drawPins();$('#ctext').focus()}drag=null};
    c.onmouseleave=()=>drag=null});
  listComments()}
function fit(c,img){const s=Math.min(c.clientWidth/img.naturalWidth,c.clientHeight/img.naturalHeight);img.dataset.base=s;img.style.width=img.naturalWidth*s+'px';img.style.height=img.naturalHeight*s+'px'}
function apply(){document.querySelectorAll('.cell img').forEach(img=>img.style.transform=`translate(${z.x}px,${z.y}px) scale(${z.s})`);drawPins()}
function toImg(c,e){const img=c.querySelector('img'),r=c.getBoundingClientRect(),b=+img.dataset.base;return{x:((e.clientX-r.left-z.x)/z.s)/(img.naturalWidth*b),y:((e.clientY-r.top-z.y)/z.s)/(img.naturalHeight*b)}}
function drawPins(){document.querySelectorAll('.pin').forEach(p=>p.remove());const v=views[cur];
  const list=vis().filter(c=>c.view===v.id&&c.x!=null).map((c,i)=>({...c,n:i+1}));if(pin)list.push({...pin,n:'+'});
  document.querySelectorAll('.cell').forEach(c=>{const img=c.querySelector('img');if(!img.dataset.base)return;const b=+img.dataset.base;
    list.forEach(p=>{const d=document.createElement('div');d.className='pin';d.textContent=p.n;d.style.left=(z.x+p.x*img.naturalWidth*b*z.s)+'px';d.style.top=(z.y+p.y*img.naturalHeight*b*z.s)+'px';d.title=p.text||'';c.appendChild(d)})})}
function vis(){return comments.filter(c=>$('#showauto').checked||(c.author||'you')==='you')}
function listComments(){const v=views[cur];const all=vis().filter(c=>c.view===v.id);let n=0;
  const top=all.filter(c=>!c.reply_to), replies=id=>comments.filter(r=>r.reply_to===id);
  const lab=k=>k?'on '+((D.versions.find(x=>x.key===k)||{}).label||(D.labels||{})[k]||k):'whole view';
  const one=(c,isReply)=>`<div class="c${isReply?' r':''}"><span class="au ${(c.author||'you').split(':')[0]}">${c.author||'you'}</span>`+
    (c.stance?`<span class="st ${c.stance}">${c.stance==='agree'?'✓ agree':'✗ disagree'}</span> `:'')+
    `${c.x!=null?`<b>${++n}</b> `:''}${esc(c.text||'')}<div class="meta">${isReply?'':lab(c.target)}${c.time?' · '+c.time:''}`+
    (!isReply?`<a data-agree="${c.cid}">agree</a><a data-disagree="${c.cid}">disagree</a><a data-reply="${c.cid}">reply</a>`:'')+
    ((c.author||'you')==='you'?`<a data-d="${c.cid}">delete</a>`:'')+`</div>`+(isReply?'':replies(c.cid).map(r=>one(r,true)).join(''))+`</div>`;
  $('#clist').innerHTML=top.length?top.map(c=>one(c,false)).join(''):'<div class="hint">No comments on this view yet: click an image to pin one, or write below.</div>';
  document.querySelectorAll('#clist a[data-d]').forEach(a=>a.onclick=()=>post({delete:a.dataset.d}));
  const v_=views[cur];
  document.querySelectorAll('#clist a[data-agree],#clist a[data-disagree]').forEach(a=>a.onclick=()=>{
    const id=a.dataset.agree||a.dataset.disagree, st=a.dataset.agree?'agree':'disagree';
    const t=prompt(st==='agree'?'Agree — anything to add? (optional)':'What is wrong with this note?','');if(t===null)return;
    post({view:v_.id,tile:v_.tile,kind:v_.kind,reply_to:id,stance:st,text:t})});
  document.querySelectorAll('#clist a[data-reply]').forEach(a=>a.onclick=()=>{replyTo=a.dataset.reply;
    $('#replying').innerHTML='replying to a comment · <a id="cancelreply">cancel</a>';$('#cancelreply').onclick=()=>{replyTo=null;$('#replying').textContent=''};$('#ctext').focus()});
  drawPins()}
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
async function post(body){try{const r=await fetch('/api/comments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});comments=await r.json()}
  catch(e){if(body.delete)comments=comments.filter(c=>c.cid!==body.delete);else comments.push({...body,author:'you',cid:'l'+comments.length,time:new Date().toISOString()});localStorage.setItem('gc_comments',JSON.stringify(comments))}
  pin=null;filt();document.querySelectorAll('#list div').forEach((d,j)=>d.classList.toggle('on',j===cur));listComments()}
$('#csave').onclick=()=>{const t=$('#ctext').value.trim();if(!t)return;const v=views[cur];
  post(replyTo?{view:v.id,tile:v.tile,kind:v.kind,reply_to:replyTo,text:t}:{view:v.id,tile:v.tile,kind:v.kind,target:$('#ctarget').value,x:pin?pin.x:null,y:pin?pin.y:null,text:t});
  $('#ctext').value='';replyTo=null;$('#replying').textContent=''};
document.querySelectorAll('#bar [data-m]').forEach(b=>b.onclick=()=>setMode(b.dataset.m));
$('#reset').onclick=()=>{z={s:1,x:0,y:0};apply()};$('#prev').onclick=()=>go(cur-1);$('#next').onclick=()=>go(cur+1);
$('#filter').oninput=()=>{filt();go(0)};$('#kind').onchange=()=>{filt();go(0)};$('#showauto').onchange=()=>{const i=cur;filt();go(i)};
addEventListener('resize',()=>render());
addEventListener('keydown',e=>{if(e.target.tagName==='TEXTAREA'||e.target.tagName==='INPUT')return;
  if(e.key==='ArrowRight')go(cur+1);else if(e.key==='ArrowLeft')go(cur-1);
  else if(e.key>='1'&&e.key<='9'){const k=D.versions[+e.key-1];if(k)setShow(k.key)}
  else if(e.key===' '){e.preventDefault();setShow(last)}});
load();
</script></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--versions", nargs="+")
    ap.add_argument("--views", default=VIEWS, help="folder of the angled views under out/ground_compare (views: earlier poses)")
    ap.add_argument("--serve", type=int)
    a = ap.parse_args(argv)
    versions = a.versions
    if versions is None:
        versions = VERSIONS.copy()
        if (OUT / a.views / ASTRA / "index.json").is_file() and (ROOT / "out" / ASTRA / "renders/top.png").is_file():
            versions.append(ASTRA)
    build(versions, a.views)
    if a.serve:
        print(f"serving on http://127.0.0.1:{a.serve}/out/ground_compare/index.html (comments -> {OUT / 'comments.json'})")
        ThreadingHTTPServer(("127.0.0.1", a.serve), Handler).serve_forever()


if __name__ == "__main__":
    main()
