// Orthographic X/Z view. Static navigation is in millimetres, actors in metres.
(() => {
  const panel=$("world"), canvas=$("terrain"), ctx=canvas.getContext("2d");
  const land=document.createElement("canvas"), heights=new Map();
  const titles=mapTitles;
  let region="wetlands",endpoint="/api/world/"+region,settings={},serial=0;
  const fields=["count","aggro","wander","respawnSeconds"];
  let step, left, top, sites=[], actors=[], visible=[], selection=null;
  let width,height,scale,zoom=1,cx,cz,drag,timer,busy=false,lastTick=-1;
  const fixed=n=>n.toFixed(2);
  const position=p=>`X ${fixed(p.x)}   Z ${fixed(p.z)}`;
  const xScreen=x=>width/2+(x-cx)*scale, yScreen=z=>height/2+(z-cz)*scale;
  const world=(u,v)=>({x:cx+(u-width/2)/scale,z:cz+(v-height/2)/scale});
  const pointer=e=>{
    const box=canvas.getBoundingClientRect();
    return [e.clientX-box.left,e.clientY-box.top];
  };

  const candidates=new Map(), history=[];
  let layers={},category="layout";
  const resources=()=>category==="resources";
  const extraGround=new Map();
  const names={wood:"Heartwood · Woodcutting",ore:"Iron ore · Mining",chest:"Treasure chests · All tiers"};
  /* Chests are placed with the resources, but the server spawns them like monsters. */
  const isChest=key=>/^chest_t\d$/.test(key||"");
  /* All tiers share the points of "chest". Each has its own count and cooldown. */
  const chestTiers=(groups=settings)=>Object.keys(groups||{}).filter(isChest).sort();
  const chestTotal=(groups=settings)=>chestTiers(groups).reduce((sum,key)=>sum+(groups[key].count||0),0);
  const spawnTypes=()=>chestTiers().length?[...Object.keys(settings).filter(key=>!isChest(key)),"chest"]:Object.keys(settings);
  const npcMode=()=>category==="npcs";
  const scenery=key=>npcMode()&&saved?.scenery?.includes(key);
  const sceneryPosts=()=>npcMode()&&sites?sites.filter(p=>scenery(p.species)&&(!species()||p.species===species())):[];
  const safeMode=()=>category==="safe";
  /* Teleports are one layout for all maps. Each leads to one on another map. */
  let gates=[],links=[],chosen=null,carried=null;
  const gateMode=()=>category==="teleports";
  const gateOf=id=>gates.find(g=>g.id===id);
  const partnerOf=g=>{const link=links.find(l=>l.includes(g.id));return link&&gateOf(link[0]===g.id?link[1]:link[0])};
  const gatesHere=()=>gates.filter(g=>g.region===region);
  const gateGap=(a,b)=>Math.hypot(a[0]-b[0],a[2]-b[2]);
  const gateText=g=>g.hub?"Travel gate":partnerOf(g)?"To "+titles[partnerOf(g).region]:"Not connected";
  /* The server keeps this ring around every gate and arrival spot safe. */
  const ringSize=()=>layers.teleports?.safeRadius||0;
  const ringSpots=()=>gatesHere().flatMap(g=>[g.position,g.approach]).map(p=>[p[0],p[2]]);
  const inRing=p=>ringSpots().some(([x,z])=>Math.hypot(x-p.x,z-p.z)<=ringSize());
  /* Monsters never spawn inside a ring. */
  const ringed=p=>category==="layout"&&inRing(p);
  function drawRings(){
    if(!$("showSafe").checked||!ringSize())return;
    const spots=ringSpots(),circle=([x,z])=>{ctx.moveTo(xScreen(x)+ringSize()*scale,yScreen(z));ctx.arc(xScreen(x),yScreen(z),ringSize()*scale,0,Math.PI*2);};
    ctx.save();ctx.beginPath();spots.forEach(circle);
    ctx.fillStyle=ctx.strokeStyle=zoneColor(0,"safe");ctx.globalAlpha=.9;ctx.lineWidth=2;ctx.stroke();
    ctx.globalAlpha=.3;ctx.fill();ctx.restore();
  }
  /* Gate and arrival spot of everything players can travel through here. */
  const teleports=()=>gatesHere().filter(g=>g.hub||partnerOf(g)).map(g=>({points:[g.position,g.approach].map(p=>[p[0],p[2]])}));
  // Combine the editable layer with the other two saved layouts. The preview
  // has its own lifecycle and never calls any of the save endpoints.
  let preview=null;
  function draftFor(view){
    const selected=selection?.kind==="site"?sites.find(s=>s.id===selection.id):selection;
    const zoneFocus=activeArea?.id?sites.find(p=>p.area===activeArea.id):null;
    const target=selected||zoneFocus||view.center;
    const point=p=>({x:p.x,z:p.z,height:p.height??heights.get(keyOf(p))?.[0]??0});
    const rows=[];
    for(const [layer,layout] of Object.entries(layers)){
      if(layer==="safe"||layer==="teleports")continue;
      const zones=layer===category?areas:layout.areas||[];
      const list=layer===category?sites:tagSites(layout.sites.map(p=>({...p})),zones);
      const groups=layer===category?settings:layout.settings;
      const taken=new Map();
      // Keep original indices stable even when sampling. Give the selected site priority.
      const indices=list.map((_,i)=>i);
      if(layer===category&&selected?.kind==="site") indices.unshift(...indices.splice(list.indexOf(selected),1));
      for(const index of indices){
        const p=list[index],key=p.key||p.species;
        const chest=key==="chest",pool=p.area&&!chest?key+"#"+p.area:key;
        const limit=chest?chestTotal(groups):p.area?zones.find(a=>a.id===p.area).count:groups?.[key]?.count;
        const n=taken.get(pool)||0;
        if(layer!=="npcs"&&!$("all3d").checked&&n>=limit)continue;
        taken.set(pool,n+1);
        if(chest){
          /* Show the active tiers, on points the server could pick. */
          const active=chestTiers(groups).flatMap(tier=>Array(groups[tier].count||0).fill(tier));
          rows.push({layer:"layout",key:active[n%active.length]||"chest_t1",index,point:point(p),yaw:p.yaw||0});
        }else rows.push({layer,key,index,point:point(p),yaw:p.yaw||0});
      }
    }
    return {focus:point(target),sites:rows,angle:view.angle,pitch:view.pitch,distance:view.distance};
  }
  function stopPreview(){
    const view=preview;
    preview=null;
    $("draftView").hidden=$("draftFrame").hidden=true;
    $("preview3d").textContent="Preview in 3D";
    if(view?.session) closeSession(view);
  }
  function closeSession(v){
    fetch(v.url,{method:"POST",keepalive:true,headers:{"Content-Type":"application/json"},
      body:JSON.stringify({action:"close",session:v.session})}).catch(()=>{});
  }
  async function syncPreview(v){
    if(preview!==v)return;
    try{
      if(!drag){
        const draft=draftFor(v), signature=JSON.stringify(draft);
        const action=!v.session?"start":signature!==v.last?"update":"poll";
        if(action!=="poll"){
          $("draftStatus").textContent=action==="start"?"Opening local Godot window…":"Rendering changes…";
          $("draftFrame").hidden=true;
        }
        const res=await api(v.url,{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({action,session:v.session,stamp:v.stamp,draft:action==="poll"?undefined:draft})});
        v.session=res.session;
        if(preview!==v){closeSession(v);return;}
        v.last=signature;
        if(res.image){
          v.stamp=res.stamp;
          $("draftFrame").src="data:image/jpeg;base64,"+res.image;
          $("draftFrame").hidden=false;
          $("draftStatus").textContent=draft.sites.length+" placements · "+position(draft.focus);
        }
      }
      setTimeout(()=>syncPreview(v),550);
    }catch(error){
      if(preview===v){stopPreview();message(error.message,true);}
    }
  }
  $("preview3d").onclick=()=>{
    if(preview)return stopPreview();
    if(!step||drag)return;
    const center=sites.find(p=>p.species===species())||sites[0]||{x:cx,z:cz};
    preview={url:endpoint+"/preview",center:{...center},angle:0,pitch:40,distance:13};
    $("draftView").hidden=false;
    $("preview3d").textContent="Close 3D";
    syncPreview(preview);
  };
  $("draftFrame").onclick=()=>document.fullscreenElement?document.exitFullscreen():$("draftFrame").requestFullscreen();
  $("orbitLeft").onclick=()=>preview.angle-=30;
  $("orbitRight").onclick=()=>preview.angle+=30;
  $("near3d").onclick=()=>preview.distance=Math.max(3,preview.distance/1.35);
  $("far3d").onclick=()=>preview.distance=Math.min(90,preview.distance*1.35);
  $("reset3d").onclick=()=>Object.assign(preview,{angle:0,pitch:60,distance:22});
  window.addEventListener("pagehide",stopPreview);
  let monsterNames={};
  const titleOf=name=>saved?.catalog?.[name]||monsterNames[name]||names[name]||label(name);
  /* Expected map and gear tier, set on the Monsters page. */
  let roster={maps:{},monsters:{}};
  window.addEventListener("rosterchange",event=>{
    const {maps,monsters}=event.detail;
    roster={maps,monsters:Object.fromEntries(monsters.map(m=>[m.species,
      {map:m.row.map,mapName:maps[m.row.map]?.name||m.row.map,tier:m.row.tier,boss:m.row.rank==="boss"}]))};
    if(!saved||category!=="layout")return;
    const chosen=$("species").value,open=!$("mobGallery").hidden;
    populateTypes();$("species").value=chosen;gallery(open);
    for(const option of $("zoneType").options)if(option.value)option.text=typeText(option.value);
  });
  const homeOf=key=>category==="layout"?roster.monsters[key]:null;
  function typeText(key){
    const home=homeOf(key);
    return titleOf(key)+(home?` · ${home.mapName} · T${home.tier}${home.boss?" boss":""}`:"");
  }
  const iconPath=key=>"/admin/monsters/"+encodeURIComponent(key)+".webp";
  function gallery(open){
    $("mobGallery").hidden=!open;
    $("browseMobs").setAttribute("aria-expanded",String(open));
  }
  $("browseMobs").onclick=()=>gallery($("mobGallery").hidden);
  function populateTypes(){
    const filter=$("species");
    filter.replaceChildren(new Option(npcMode()?"All NPCs":resources()?"All resources":"All species",""));
    gallery(false);
    $("mobGallery").replaceChildren();
    $("browseMobs").hidden=category!=="layout";
    const keys=(saved.catalog?Object.keys(saved.catalog):spawnTypes()).sort((a,b)=>titleOf(a).localeCompare(titleOf(b)));
    if(npcMode()){
      for(const ambient of [false,true]){
        const group=document.createElement("optgroup");
        group.label=ambient?"Scenery NPCs":"Interactive NPCs";
        for(const key of keys)if(!!scenery(key)===ambient)group.append(new Option(titleOf(key),key));
        if(group.children.length)filter.append(group);
      }
      return;
    }
    if(category!=="layout"){
      for(const key of keys) filter.add(new Option(titleOf(key),key));
      return;
    }
    /* Monsters made for this map first, then the others by closest tier. */
    const mapTier=roster.maps[region]?.tier||1;
    const rank=key=>{const home=homeOf(key);return home?[home.boss?1:0,home.tier]:[2,9]};
    const order=(a,b)=>rank(a)[0]-rank(b)[0]||rank(a)[1]-rank(b)[1]||titleOf(a).localeCompare(titleOf(b));
    const gap=key=>{const tier=homeOf(key)?.tier??99;return tier<mapTier?mapTier-tier+2:tier-mapTier};
    const native=keys.filter(key=>homeOf(key)?.map===region).sort(order);
    const others=keys.filter(key=>homeOf(key)?.map!==region).sort((a,b)=>gap(a)-gap(b)||order(a,b));
    for(const group of [native,others]){
      if(!group.length)continue;
      const options=document.createElement("optgroup");
      options.label=group===native?`Belongs on ${titles[region]||label(region)} (T${mapTier} map)`:"Belongs on other maps";
      filter.append(options);
      const heading=document.createElement("h3");
      heading.textContent=options.label;
      $("mobGallery").append(heading);
      for(const key of group){
        options.append(new Option(typeText(key),key));
        const button=document.createElement("button"), image=document.createElement("img");
        image.loading="lazy";image.alt="";image.src=iconPath(key);
        const home=homeOf(key),note=document.createElement("small");
        note.textContent=home?`${home.mapName} · T${home.tier}${home.boss?" boss":""}`:"";
        button.append(image,titleOf(key),note);
        button.onclick=()=>{
          if(saving||drag)return;
          filter.value=key;selection=null;if(tool!=="polygon")showArea(null);gallery(false);
          controls();draw();filter.focus({preventScroll:true});
        };
        $("mobGallery").append(button);
      }
    }
  }
  function groundCell(p,kind){
    return npcMode()?originalSpot(p,kind)||flatCell(p):candidates.get(keyOf(p));
  }
  /* A service has furniture where it belongs, so that ground counts as blocked. Close by, it snaps there. */
  function originalSpot(p,kind){
    const spot=(saved?.cityServices||[]).find(row=>row.key===kind&&Math.hypot(row.x-p.x,row.z-p.z)<1);
    return spot&&{x:spot.x,z:spot.z,height:spot.height};
  }
  /* Walkable ground with nothing above or below it. */
  function flatCell(p){
    const levels=heights.get(keyOf(p));
    if(levels?.length!==1) return null;
    return {x:(Math.floor(p.x/step)+.5)*step,z:(Math.floor(p.z/step)+.5)*step,height:levels[0]};
  }
  const picked=()=>selection?.kind==="site"?sites.find(p=>p.id===selection.id):null;
  const tuningType=()=>species()||picked()?.species;
  const tools=Array.from(panel.querySelectorAll("[data-tool]"));
  let tool="pan";
  for(const button of tools) button.onclick=()=>{
    if(!step||saving||drag)return;
    tool=button.dataset.tool;
    if(!safeMode()||tool==="polygon")showArea(null);
    if(areaToggles[category])$(areaToggles[category]).checked=true;
    if(tool==="polygon")selection=null;
    $("showSites").checked=true;
    if((tool==="add"||tool==="paint")&&!species()&&picked()) $("species").value=picked().species;
    controls();draw();
    if((tool==="add"||tool==="paint")&&!species()) $("species").focus();
  };
  $("species").onchange=()=>{selection=null;if(tool!=="polygon")showArea(null);};
  $("showSites").onchange=()=>{if(!$("showSites").checked)selection=null;};
  function deletePlacement(site){
    if(!site||saving||drag||!sites.includes(site))return;
    checkpoint();
    sites.splice(sites.indexOf(site),1);
    selection=null;
    const g=settings[site.species];
    const remaining=sites.filter(p=>p.species===site.species&&p.area===site.area).length;
    const zone=areas.find(a=>a.id===site.area);
    if(zone){
      zone.count=Math.min(zone.count,remaining);
      if(!remaining)areas=areas.filter(a=>a!==zone);
      showArea(remaining?zone:null);
    }
    let note=titleOf(site.species)+(npcMode()?" removed.":" spawn point removed.");
    if(!zone&&g&&g.count>remaining){
      g.count=remaining;
      note+=" Max active reduced to "+remaining+".";
    }
    controls(note+" Undo or save changes.");draw();
  }
  $("deletePicked").onclick=()=>deletePlacement(picked());
  function rotate(degrees){
    const p=picked();
    if(saving||!Number.isFinite(degrees)) return;
    degrees=Math.max(-360,Math.min(360,degrees));
    if(p&&p.yaw!==degrees){checkpoint();p.yaw=degrees;}
    $("yaw").value=degrees;
    controls();draw();
  }
  $("yaw").onchange=()=>rotate(Number($("yaw").value));
  $("turnLeft").onclick=()=>rotate((Number($("yaw").value)+45)%360);
  $("turnRight").onclick=()=>rotate((Number($("yaw").value)-45)%360);
  let paint={}, saved, saving=false, hover;
  const species=()=>$("species").value;
  const mode=()=>tool;
  const keyOf=p=>Math.floor(p.x/step)+","+Math.floor(p.z/step);
  const inside=(p,area)=>!area?.length||area.some(([x,z,r])=>Math.hypot(x-p.x,z-p.z)<=r);
  const close=(p,q)=>npcMode()?Math.hypot(p.x-q.x,p.z-q.z)<1&&Math.abs(p.height-q.height)<2:Math.hypot(p.x-q.x,p.z-q.z,p.height-q.height)<=2;
  /* Sites too close to another one. The 2 m grid keeps this quick on maps with thousands. */
  function crowded(){
    const cells=new Map(),result=new Set();
    for(const p of sites){
      const x=Math.floor(p.x/2),z=Math.floor(p.z/2);
      for(let i=x-1;i<=x+1;i++)for(let j=z-1;j<=z+1;j++)
        for(const q of cells.get(i+","+j)||[])if(close(p,q)){result.add(p);result.add(q);}
      const cell=x+","+z;
      if(!cells.has(cell))cells.set(cell,[]);
      cells.get(cell).push(p);
    }
    return result;
  }
  // Polygon membership is explicit so overlapping areas never steal each other's sites.
  let areas=[], outline=[], activeArea=null, nextArea=1;
  // Red ground spawns monsters, green ground is safe. Resources keep mixed hues.
  const zoneColor=(id,layer=category)=>layer==="layout"?"#ff4b40":layer==="safe"?"#3ddc6f":"hsl("+((id*137.508+48)%360)+" 88% 65%)";
  const areaToggles={safe:"showSafe",layout:"showMonsterAreas",resources:"showResourceAreas"};
  const areasShown=()=>!areaToggles[category]||$(areaToggles[category]).checked;
  const areaSites=id=>sites.filter(p=>p.area===id);
  function tagSites(list,zones){
    const grouped={};
    for(const p of list)(grouped[p.species]??=[]).push(p);
    for(const a of zones)for(const i of a.indices)grouped[a.species][i].area=a.id;
    return list;
  }
  function encodeAreas(){
    if(safeMode())return areas.map(({id,vertices})=>({id,vertices}));
    return areas.map(a=>{
      const indices=[];
      let i=0;
      for(const p of sites)if(p.species===a.species){
        if(p.area===a.id)indices.push(i);
        i++;
      }
      return {...a,indices};
    });
  }
  function contains(vertices,p){
    let hit=false;
    for(let i=0,j=vertices.length-1;i<vertices.length;j=i++){
      const [x,y]=vertices[i],[u,v]=vertices[j];
      if((y>p.z)!==(v>p.z)&&p.x<(u-x)*(p.z-y)/(v-y)+x)hit=!hit;
    }
    return hit;
  }
  function edgesMeet(a,b,c,d){
    const cross=([x,y],[u,v],[s,t])=>(u-x)*(t-y)-(v-y)*(s-x);
    const overlap=(a,b,c,d)=>Math.max(a,b)>=Math.min(c,d)&&Math.max(c,d)>=Math.min(a,b);
    return overlap(a[0],b[0],c[0],d[0])&&overlap(a[1],b[1],c[1],d[1])&&
      cross(a,b,c)*cross(a,b,d)<=0&&cross(c,d,a)*cross(c,d,b)<=0;
  }
  function polygonsMeet(p,q){
    return p.some((a,i)=>q.some((c,j)=>edgesMeet(a,p[(i+1)%p.length],c,q[(j+1)%q.length])))||
      contains(p,{x:q[0][0],z:q[0][1]})||contains(q,{x:p[0][0],z:p[0][1]});
  }
  /* What keeps the map from being saved, and the zone and spawn that clash. */
  let blocker="", clash=null;
  /* The server repeats this check when either layer is saved. */
  function safeConflict(zones,monsterAreas,spawns){
    for(const zone of zones){
      const area=monsterAreas.find(a=>polygonsMeet(zone.vertices,a.vertices));
      if(area){clash={zone,area};return "Safe zone "+zone.id+" touches monster area #"+area.id+" ("+titleOf(area.species)+"). Move or reshape one of them.";}
      const spawn=spawns.find(p=>contains(zone.vertices,p));
      if(spawn){clash={zone,spawn};return "Safe zone "+zone.id+" covers a "+titleOf(spawn.species)+" spawn point at "+position(spawn)+". Move or reshape one of them.";}
    }
    return "";
  }
  function simple(vertices){
    const n=vertices.length;
    let area=0;
    for(let i=0;i<n;i++){
      const a=vertices[i],b=vertices[(i+1)%n];
      if(a[0]===b[0]&&a[1]===b[1])return false;
      area+=a[0]*b[1]-a[1]*b[0];
      for(let j=i+2;j<n;j++){
        if(!i&&j===n-1)continue;
        const c=vertices[j],d=vertices[(j+1)%n];
        if(edgesMeet(a,b,c,d))return false;
      }
    }
    return Math.abs(area)>.001;
  }
  function showArea(a){
    activeArea=a;
    outline=[];
    $("zonePanel").hidden=!a;
    $("zoneSpawn").hidden=$("applyZone").hidden=safeMode();
    if(!a)return;
    if(safeMode()){
      $("rerollZone").hidden=true;
      $("zoneTitle").textContent="Safe zone "+a.id;
      $("deleteZone").textContent="Delete zone";
      $("zoneHint").className="";
      $("zoneHint").textContent="Choose Move to drag the zone or its corners.";
      return;
    }
    const fresh=!a.id;
    $("zoneTitle").textContent=fresh?"New polygon":"Polygon "+a.id;
    $("zoneType").value=a.species;
    $("zoneSize").value=fresh?5:areaSites(a.id).length;
    $("zoneMax").value=fresh?1:a.count;
    $("applyZone").textContent=fresh?"Generate":"Apply";
    $("rerollZone").hidden=fresh;
    $("deleteZone").textContent=fresh?"Cancel":"Delete area";
    $("zoneHint").className="";
    $("zoneHint").textContent=fresh?"Generate points on clear ground inside the outline.":"Apply changes before saving. Re-roll replaces only this polygon’s points.";
  }
  function refreshAreas(){
    const shown=key=>key===category?areas:layers[key]?.areas||[];
    $("resourceAreaToggle").hidden=!step||!resources()&&!shown("resources").length;
    $("numSafe").textContent=step?shown("safe").length:"–";
    $("numMonsterAreas").textContent=step?shown("layout").length:"–";
    $("zonePicker").hidden=!areas.length;
    $("zoneList").replaceChildren(new Option("Select polygon…",""));
    if(safeMode())for(const a of areas)$("zoneList").add(new Option("Safe zone "+a.id,a.id));
    else for(const a of areas)$("zoneList").add(new Option("#"+a.id+" · "+titleOf(a.species)+" · "+(a.species==="chest"?"":a.count+"/")+areaSites(a.id).length,a.id));
    $("zoneList").value=activeArea?.id||"";
    for(const id of ["applyZone","rerollZone","deleteZone","zoneList","zoneType","zoneSize","zoneMax"])$(id).disabled=saving;
  }
  $("zoneList").onchange=()=>{
    selection=null;tool="pan";$("species").value="";
    showArea(areas.find(a=>a.id===Number($("zoneList").value)));
    controls();draw();
  };
  function polygonClick(p){
    if(outline.length&&Math.hypot(outline[0][0]-p.x,outline[0][1]-p.z)*scale<=12){
      if(outline.length<3||!simple(outline))return controls("Use at least three corners without crossing edges. Backspace removes the last corner.");
      if(safeMode()){
        if(areas.length>=128)return controls("128 safe zones per map.");
        checkpoint();
        const zone={id:nextArea++,vertices:outline};
        areas.push(zone);tool="move";showArea(zone);controls();draw();
        return;
      }
      tool="pan";
      showArea({id:0,vertices:outline,species:species()});
      controls();draw();
      $("zoneType").focus({preventScroll:true});
      return;
    }
    if(outline.length>=128)return controls("128 corners reached. Click the first corner to close.");
    outline.push([+p.x.toFixed(3),+p.z.toFixed(3)]);
    controls();draw();
  }
  /* Bosses live one at a time, and resources have a limit. Monsters have none. */
  const most=key=>saved.maxCount[key]??Infinity;
  function generateArea(reroll){
    const a=activeArea;
    if(!a||saving)return;
    const key=$("zoneType").value,n=$("zoneSize").valueAsNumber,chest=key==="chest",count=chest?0:$("zoneMax").valueAsNumber;
    const fail=text=>{ $("zoneHint").className="invalid";$("zoneHint").textContent=text; };
    if(!spawnTypes().includes(key))return fail("Choose a spawn type.");
    if(!Number.isInteger(n)||n<1||!Number.isInteger(count)||count<0||count>n)
      return fail("Use at least 1 point and a whole maximum from 0 to the point count.");
    if(!a.id&&areas.length>=128)return fail("128 polygons per layer.");
    const blocked=category==="layout"&&(layers.safe?.areas||[]).find(z=>polygonsMeet(z.vertices,a.vertices));
    if(blocked)return fail("This area touches safe zone "+blocked.id+". Draw it elsewhere or move the zone.");
    const remaining=chest?0:most(key)-settings[key].count-areas.filter(b=>b!==a&&b.species===key).reduce((s,b)=>s+b.count,0);
    if(count>remaining)return fail("Only "+Math.max(0,remaining)+" active slots remain for "+titleOf(key)+".");
    const others=sites.filter(p=>p.area!==a.id);
    const keep=reroll?[]:areaSites(a.id).slice(0,n);
    const chosen=[...keep];
    if(chosen.length<n){
      const pool=[];
      const xs=a.vertices.map(v=>v[0]),zs=a.vertices.map(v=>v[1]);
      const left=Math.min(...xs),right=Math.max(...xs),top=Math.min(...zs),bottom=Math.max(...zs);
      for(const p of candidates.values())
        if(p.x>=left&&p.x<=right&&p.z>=top&&p.z<=bottom&&contains(a.vertices,p)&&!ringed(p))pool.push(p);
      if(pool.length<n)return fail("Only "+pool.length+" clear cells inside. Reduce the count or draw a larger area.");
      let best=0;
      for(let attempt=0;attempt<5&&chosen.length<n;attempt++){
        chosen.length=keep.length;
        // A 2 m grid bounds spacing checks even when the map is nearly full.
        const buckets=new Map();
        function reserve(p){
          const x=Math.floor(p.x/2),z=Math.floor(p.z/2);
          for(let i=x-1;i<=x+1;i++)for(let j=z-1;j<=z+1;j++)
            if(buckets.get(i*2048+j)?.some(q=>close(p,q)))return false;
          const cell=x*2048+z;
          if(!buckets.has(cell))buckets.set(cell,[]);
          buckets.get(cell).push(p);
          return true;
        }
        for(const p of others)reserve(p);
        for(const p of keep)reserve(p);
        for(let i=pool.length;i>0&&chosen.length<n;){
          const j=Math.floor(Math.random()*i--),p=pool[j];
          pool[j]=pool[i];pool[i]=p;
          if(reserve(p))chosen.push(p);
        }
        best=Math.max(best,chosen.length);
      }
      if(chosen.length<n)return fail("Found room for "+best+" of "+n+" points with 2 m spacing. Reduce the count or draw a larger area.");
    }
    checkpoint();
    const id=a.id||nextArea++;
    const zone={id,species:key,count,vertices:a.vertices};
    if(a.id)areas[areas.indexOf(a)]=zone;else areas.push(zone);
    sites=others.concat(chosen.map(p=>({...p,kind:"site",species:key,area:id,id:p.id??++serial})));
    selection=null;$("species").value="";$("showSites").checked=true;
    showArea(zone);controls("Polygon "+id+" · "+n+" points · "+(chest?"":count+" max active · ")+"Unsaved");draw();
  }
  for(const id of ["zoneSize","zoneMax","zoneType"])$(id).oninput=()=>controls();
  $("applyZone").onclick=()=>generateArea(false);
  $("rerollZone").onclick=()=>generateArea(true);
  $("deleteZone").onclick=()=>{
    if(!activeArea||saving)return;
    if(activeArea.id){
      checkpoint();
      sites=sites.filter(p=>p.area!==activeArea.id);
      areas=areas.filter(a=>a!==activeArea);
    }
    showArea(null);selection=null;controls();draw();
  };
  /* Handles of the selected safe zone: corners, then the middle of each edge. */
  const middles=vertices=>vertices.map(([x,z],i)=>{const [u,v]=vertices[(i+1)%vertices.length];return [(x+u)/2,(z+v)/2]});
  const nearest=(list,p,reach)=>{
    const gap=([x,z])=>Math.hypot(x-p.x,z-p.z)*scale;
    const best=list.reduce((b,v,i)=>b<0||gap(v)<gap(list[b])?i:b,-1);
    return best>=0&&gap(list[best])<=reach?best:-1;
  };
  /* Handles of a zone that looks tiny would hide it, so it only moves whole. */
  const roomy=a=>[0,1].some(i=>{const list=a.vertices.map(v=>v[i]);return (Math.max(...list)-Math.min(...list))*scale>=60});
  function drawAreas(){
    ctx.save();
    for(const layer of ["resources","layout","safe"]){
      if(layer===category||!$(areaToggles[layer]).checked)continue;
      ctx.setLineDash([6,5]);
      for(const a of layers[layer]?.areas||[]){
        ctx.beginPath();
        for(const [x,z] of a.vertices)ctx.lineTo(xScreen(x),yScreen(z));
        ctx.closePath();ctx.fillStyle=zoneColor(a.id+.5,layer);ctx.globalAlpha=.2;ctx.fill();
        ctx.strokeStyle=ctx.fillStyle;ctx.globalAlpha=.9;ctx.lineWidth=2;ctx.stroke();
      }
      ctx.setLineDash([]);
      if(layer==="layout"&&safeMode()){
        ctx.strokeStyle=zoneColor(0,layer);ctx.lineWidth=1.5;
        for(const p of layers.layout?.sites||[]){
          ctx.beginPath();ctx.arc(xScreen(p.x),yScreen(p.z),4,0,Math.PI*2);ctx.stroke();
        }
      }
      ctx.globalAlpha=1;
    }
    if($("showGates").checked)drawGates();
    if(areasShown())for(const a of areas){
      const selected=a===activeArea;
      ctx.beginPath();
      for(const [x,z] of a.vertices)ctx.lineTo(xScreen(x),yScreen(z));
      ctx.closePath();
      ctx.fillStyle=zoneColor(a.id);ctx.globalAlpha=selected ? .36 : .23;ctx.fill();
      ctx.globalAlpha=1;ctx.strokeStyle=selected?"white":zoneColor(a.id);ctx.lineWidth=selected?3:2;ctx.stroke();
      const [x,z]=a.vertices[0],label="#"+a.id;
      const lift=safeMode()?(z-Math.min(...a.vertices.map(v=>v[1])))*scale+10:0;
      ctx.fillStyle="#211610";ctx.fillRect(xScreen(x)-3,yScreen(z)-14-lift,ctx.measureText(label).width+8,18);
      ctx.fillStyle=zoneColor(a.id);ctx.fillText(label,xScreen(x),yScreen(z)-lift);
      if(safeMode()&&selected&&roomy(a))for(const [list,size] of [[middles(a.vertices),3],[a.vertices,5]])for(const [x,z] of list){
        ctx.beginPath();ctx.arc(xScreen(x),yScreen(z),size,0,Math.PI*2);
        ctx.fillStyle="white";ctx.fill();ctx.strokeStyle="#0d3a1c";ctx.lineWidth=1.5;ctx.stroke();
      }
    }
    drawRings();
    if(clash){
      ctx.strokeStyle="#ff63ac";ctx.lineWidth=4;
      for(const a of [clash.zone,clash.area])if(a){
        ctx.beginPath();
        for(const [x,z] of a.vertices)ctx.lineTo(xScreen(x),yScreen(z));
        ctx.closePath();ctx.stroke();
      }
      if(clash.spawn){ctx.beginPath();ctx.arc(xScreen(clash.spawn.x),yScreen(clash.spawn.z),10,0,Math.PI*2);ctx.stroke();}
    }
    const path=activeArea?.id===0?activeArea.vertices:outline;
    if(path.length){
      ctx.beginPath();
      for(const [x,z] of path)ctx.lineTo(xScreen(x),yScreen(z));
      if(outline.length&&hover)ctx.lineTo(xScreen(hover.x),yScreen(hover.z));
      ctx.closePath();ctx.fillStyle="#69dcff44";ctx.fill("evenodd");
      ctx.strokeStyle="#aff1ff";ctx.lineWidth=2;ctx.setLineDash([6,4]);ctx.stroke();
      ctx.setLineDash([]);
      path.forEach(([x,z],i)=>{
        ctx.beginPath();ctx.arc(xScreen(x),yScreen(z),i?4:9,0,Math.PI*2);
        ctx.fillStyle=i?"#aff1ff":"#ffdc84";ctx.fill();ctx.strokeStyle="#24170f";ctx.stroke();
      });
    }
    ctx.restore();
  }
  function restore(layout){
    showArea(null);
    gates=structuredClone(layers.teleports?.gates||[]);
    links=structuredClone(layers.teleports?.links||[]);
    areas=structuredClone(layout.areas||[]);
    nextArea=1+Math.max(0,...areas.map(a=>a.id));
    sites=(layout.sites||[]).map((s,i)=>({...s,kind:"site",species:s.key||s.species,id:s.id??i+1}));
    if(!safeMode())tagSites(sites,areas);
    serial=npcMode()?Math.max(999,...sites.map(p=>p.id)):sites.length;
    settings=structuredClone(layout.settings||{});
    paint=structuredClone(layout.paint||{});
    history.length=0;
    selection=null;
  }
  function checkpoint(){
    if(history.length>=50) history.shift();
    history.push(structuredClone({sites,paint,settings,areas,gates,links}));
  }
  function rollback(){({sites,paint,settings,areas,gates,links}=history.pop());}
  function editFields(){
    const name=activeArea?$("zoneType").value:tuningType(), g=settings[name];
    const chest=name==="chest";
    $("zoneMax").parentElement.hidden=chest;
    $("chestControls").hidden=!chest;
    if(chest)chestFields();
    $("deletePicked").hidden=safeMode()||gateMode();
    $("deletePicked").disabled=!picked()||saving||!!drag;
    $("deletePicked").textContent=npcMode()?"Delete selected NPC":"Delete selected spawn point";
    $("typeHelp").hidden=npcMode()||safeMode()||gateMode()||!!g||chest||!!activeArea;
    $("typeHelp").textContent="Choose a type or select a gold ring to set the maximum and cooldown.";
    $("populationControls").hidden=!g;
    const icon=$("monsterIcon");
    const choice=$("choiceIcon");
    choice.hidden=icon.hidden=!step||category!=="layout"||!g;
    if(!icon.hidden&&icon.dataset.key!==name){
      icon.dataset.key=name;
      icon.alt=titleOf(name);
      choice.src=icon.src=iconPath(name);
    }
    if(!g) return;
    $("groupName").textContent=typeText(name)+(activeArea?" · Shared settings":" · Manual points");
    const count=sites.filter(p=>p.species===name&&!p.area).length;
    $("limits").textContent=count+" manual points · "+(g.count??"–")+" max active. "+
      (region==="dragon_lair"&&name.startsWith("black_dragon_brood_")?"Summoned by the dragon only.":
       "After cooldown, the server picks a random free point"+(name==="gloomfang"?" in the pack’s den":"")+". Set max to 0 to disable.")+
      (resources()?"":" Leash "+saved.leash[name]+" m.");
    if(activeArea)$("limits").textContent="Cooldown and behavior apply to every "+titleOf(name)+" on this map.";
    const passive=saved.passiveSpecies?.includes(name);
    if(passive) $("limits").textContent+=" Only retaliates when attacked.";
    if(!resources()) $("aggro").max=$("wander").max=saved.leash[name];
    $("count").max=Number.isFinite(most(name))?most(name):"";
    for(const id of fields){
      $(id).parentElement.hidden=(id==="count"&&!!activeArea)||(resources()&&["aggro","wander"].includes(id));
      $(id).disabled=saving||(id==="aggro"&&passive);
      if(document.activeElement!==$(id)) $(id).value=g[id]??"";
    }
  }
  /* One row per tier: how many are out at a time, and how fast they return. */
  function chestFields(){
    const tiers=chestTiers(),rows=$("chestTiers");
    if(rows.children.length!==tiers.length)rows.replaceChildren(...tiers.map(key=>{
      const row=document.createElement("tr"),head=document.createElement("th");
      head.scope="row";head.textContent=titleOf(key);
      row.append(head,...[["count",0,128,"max active"],["respawnSeconds",1,86400,"cooldown in seconds"]].map(([id,min,max,text])=>{
        const cell=document.createElement("td"),input=document.createElement("input");
        Object.assign(input,{type:"number",min,max});
        input.dataset.key=key;input.dataset.field=id;
        input.setAttribute("aria-label",titleOf(key)+" "+text);
        input.oninput=()=>{
          if(saving||!settings[key])return;
          checkpoint();
          settings[key][id]=input.value===""?null:Number(input.value);
          controls();draw();
        };
        cell.append(input);return cell;
      }));
      return row;
    }));
    for(const input of rows.querySelectorAll("input")){
      input.disabled=saving;
      if(document.activeElement!==input)input.value=settings[input.dataset.key][input.dataset.field]??"";
    }
    $("chestLimits").textContent=sites.filter(p=>p.species==="chest").length+" spawn points for all tiers · "+chestTotal()+" chests at a time. "+
      "After its cooldown, a chest of any tier appears on a random free point. Set max to 0 to leave a tier out.";
  }
  for(const id of fields) $(id).oninput=()=>{
    const name=activeArea?$("zoneType").value:tuningType();
    if(!settings[name]||saving) return;
    checkpoint();
    settings[name][id]=$(id).value===""?null:Number($(id).value);
    controls();
  };
  function allowed(p){
    return p.area?contains(areas.find(a=>a.id===p.area).vertices,p):inside(p,paint[p.species]);
  }
  function problem(){
    clash=null;
    if(gateMode()) return gateProblem();
    if(npcMode()) return sites.length>160?"At most 160 NPCs per region.":"";
    if(safeMode()){
      const bad=areas.find(a=>!simple(a.vertices));
      if(bad)return "The edges of safe zone "+bad.id+" cross.";
      return safeConflict(areas,layers.layout?.areas||[],layers.layout?.sites||[]);
    }
    if(category==="layout"){
      const clash=safeConflict(layers.safe?.areas||[],areas,sites);
      if(clash)return clash;
    }
    const spots=sites.filter(p=>p.species==="chest").length;
    if(chestTotal()>spots)return "Chests need "+(chestTotal()-spots)+" more spawn point(s) or lower maximums.";
    for(const [name,g] of Object.entries(settings)){
      const n=isChest(name)?Infinity:sites.filter(p=>p.species===name&&!p.area).length;
      const reserved=areas.filter(a=>a.species===name).reduce((sum,a)=>sum+a.count,0);
      if(g.count+reserved>most(name))return titleOf(name)+" exceeds its combined active limit.";
      if(!Number.isInteger(g.count)||g.count<0)return titleOf(name)+" · Active count must be a whole number.";
      if(g.count>n) return titleOf(name)+" needs "+(g.count-n)+" more spawn point(s) or a lower maximum.";
      if(!Number.isInteger(g.respawnSeconds)||g.respawnSeconds<1||g.respawnSeconds>86400)
        return titleOf(name)+" · Respawn must be 1–86400 whole seconds.";
      if(!resources()&&[g.aggro,g.wander].some(x=>!Number.isFinite(x)||x<0||x>saved.leash[name]))
        return titleOf(name)+" · Radii must be 0–"+saved.leash[name]+" m.";
    }
    const tight=crowded();

    for(const p of sites){
      if(!candidates.has(keyOf(p))) return "Choose clear ground away from entrances and narrow paths.";
      if(!allowed(p)) return label(p.species)+" has sites outside its territory. Distribute or extend the area.";
      if(tight.has(p)) return "Sites must be more than 2 m apart.";
    }
    return "";
  }
  function missingServices(){
    if(!npcMode()) return [];
    return (saved?.cityServices||[]).filter(row=>!sites.some(site=>site.id===row.id));
  }
  $("cityServices").onclick=()=>{
    if(saving||drag||!step) return;
    const additions=missingServices();
    if(!additions.length) return;
    const blocked=additions.find(row=>sites.some(site=>close(row,site)));
    if(blocked) return controls("Move the NPC near "+position(blocked)+" to make room for "+titleOf(blocked.key)+".");
    if(sites.length+additions.length>160) return controls("There is room for 160 NPCs. Remove some before adding services.");
    checkpoint();
    for(const row of additions) sites.push({...row,kind:"site",species:row.key});
    $("species").value="";
    $("showSites").checked=true;
    controls("Added "+additions.length+" missing services. Review the markers, then save the map.");
    draw();
  };
  $("findScenery").onclick=()=>{
    if(saving||drag||!step)return;
    const posts=sceneryPosts();
    if(!posts.length)return;
    selection=posts[(posts.indexOf(picked())+1)%posts.length];
    $("showSites").checked=true;
    tool="pan";
    cx=selection.x;cz=selection.z;
    zoom=Math.max(zoom,10);
    controls();draw();
  };
  function controls(note=""){
    const extras=sceneryPosts();
    $("findScenery").disabled=saving||!step||!!drag||!extras.length;
    $("findScenery").textContent="Find scenery NPC ("+extras.length+")";
    $("cityServices").hidden=!missingServices().length;
    $("cityServices").disabled=saving||!step||!!drag;
    $("preview3d").disabled=!step;
    $("browseMobs").disabled=!step||saving;
    refreshAreas();editFields();gatePanel();
    canvas.dataset.mode=tool;
    for(const button of tools){
      button.disabled=!step||saving;
      button.setAttribute("aria-pressed",String(button.dataset.tool===tool));
      button.hidden=button.dataset.tool==="polygon"?npcMode()||gateMode():button.dataset.tool==="paint"?category!=="layout":button.dataset.tool==="add"&&safeMode();
      if(button.dataset.tool==="polygon") button.textContent=safeMode()?"Draw safe zone":"Draw polygon";
      if(button.dataset.tool==="add") button.textContent=npcMode()?"Place NPC":gateMode()?"Add teleport":"Add spawn point";
    }
    $("category").disabled=saving||!step;
    $("regionChoice").disabled=saving||!$("regionChoice").length;
    $("safeGates").disabled=saving||!step||!teleports().length;
    const pending=activeArea&&!safeMode()&&(activeArea.id===0||activeArea.species!==$("zoneType").value||
      activeArea.species!=="chest"&&activeArea.count!==$("zoneMax").valueAsNumber||areaSites(activeArea.id).length!==$("zoneSize").valueAsNumber);
    const error=problem(), area=paint[species()]?.length;
    const editing=mode()==="paint";
    $("radius").hidden=!editing;
    $("clearArea").disabled=saving||!area;
    $("scatter").disabled=saving||!area||!sites.some(p=>p.species===species());
    $("scatter").hidden=$("clearArea").hidden=!editing;
    $("undo").disabled=$("revert").disabled=saving||!history.length;
    /* With edits waiting, Save stays clickable and says what is in the way. */
    blocker=error||(outline.length?"Close the shape first: click its gold starting corner, or press Esc to drop it.":
      pending?"Apply the polygon in the right panel first.":"");
    const waiting=history.length||outline.length||pending;
    $("saveMap").disabled=saving||!waiting||!!drag;
    $("saveMap").classList.toggle("blocked",!!waiting&&!!blocker);
    $("saveMap").title=waiting?blocker:"Nothing to save.";
    $("feedback").className=error?"invalid":"";
    const hint=tool==="polygon"?"Click corners, then click the gold starting point to close · Backspace undoes a corner · Esc cancels":
      pending?"Apply the polygon in the right panel before saving.":npcMode()?(mode()==="add"?"Choose an NPC and click walkable ground to place it.":mode()==="move"?"Drag an NPC marker to reposition.":mode()==="remove"?"Click a marker to remove the NPC.":"Click to select · Drag to pan · Scroll to zoom"):
      gateMode()?(mode()==="add"?"Click walkable ground to place a teleport.":mode()==="move"?"Drag a diamond to move a teleport, or its small circle to move the arrival spot.":mode()==="remove"?"Click a diamond to delete the teleport.":""):
      safeMode()?(mode()==="move"?"Drag a zone to move it, a corner to reshape it, or a small dot to add a corner.":mode()==="remove"?"Click a corner to remove it, or a zone to delete it.":""):
      mode()==="add"?(species()?"Click clear ground to add a possible spawn point.":"Choose a type above, then click to add possible spawn points."):
      mode()==="remove"?"Click a gold ring to remove that site.":"";
    $("feedback").textContent=note||(!step?"Loading navigation…":error)||hint||(saving?"Saving…":editing&&!species()?"Select a species to paint.":
      (history.length?"Unsaved · Valid placement":"Saved layout")+" · "+
      (gateMode()?"Click a diamond to connect it · Drag to pan · Scroll to zoom":safeMode()?"Click a zone to select it · Drag to pan · Scroll to zoom":editing?"Drag to paint · Brush radius "+$("radius").value+" m":mode()==="move"?"Drag a gold ring to move its spawn.":"Drag to pan · Scroll to zoom"));
  }
  function stamp(p){
    const area=paint[drag.name]??=[];
    const r=Number($("radius").value);
    if(area.length>=200) return controls("Brush limit reached. Clear or undo a stroke.");
    if(!area.some(([x,z,radius])=>radius>=r&&Math.hypot(x-p.x,z-p.z)<r*.3))
      area.push([+fixed(p.x),+fixed(p.z),r]);
  }
  function territory(){
    for(const [name,area] of Object.entries(paint)){
      if(species()&&name!==species()) continue;
      ctx.beginPath();
      for(const [x,z,r] of area){
        ctx.moveTo(xScreen(x)+r*scale,yScreen(z));
        ctx.arc(xScreen(x),yScreen(z),r*scale,0,Math.PI*2);
      }
      ctx.fillStyle="#ffb53455";ctx.fill();
    }
    if(hover&&mode()==="paint"&&species()){
      ctx.beginPath();ctx.arc(xScreen(hover.x),yScreen(hover.z),Number($("radius").value)*scale,0,Math.PI*2);
      ctx.strokeStyle="#ffeaaa";ctx.stroke();
    }
  }
  $("scatter").onclick=()=>{
    const name=species(), area=paint[name];
    const group=sites.filter(p=>p.species===name&&!p.area);
    const used=sites.filter(p=>p.species!==name||p.area);
    // Enumerate only cells covered by a stamp, then sample without replacement.
    const options=new Set();
    for(const [x,z,r] of area){
      for(let a=Math.floor((x-r)/step);a<=(x+r)/step;a++)
        for(let b=Math.floor((z-r)/step);b<=(z+r)/step;b++){
          const p=candidates.get(a+","+b);
          if(p&&Math.hypot(p.x-x,p.z-z)<=r&&!ringed(p)) options.add(p);
        }
    }
    const pool=[...options], chosen=[];
    while(pool.length&&chosen.length<group.length){
      const i=Math.floor(Math.random()*pool.length), p=pool[i];
      pool[i]=pool.at(-1);pool.pop();
      if(used.some(q=>close(p,q))) continue;
      used.push(p);chosen.push(p);
    }
    if(chosen.length<group.length) return controls("Only "+chosen.length+" of "+group.length+" fit. Paint more clear ground.");
    checkpoint();
    group.forEach((p,i)=>Object.assign(p,chosen[i]));
    $("showSites").checked=true;
    controls();draw();
  };
  $("clearArea").onclick=()=>{checkpoint();delete paint[species()];controls();draw();};
  $("undo").onclick=()=>{showArea(null);selection=null;rollback();controls();draw();};
  $("revert").onclick=()=>{restore(saved);controls();draw();};
  $("saveMap").onclick=async()=>{
    if(saving||drag) return;
    if(blocker){
      message("Not saved. "+blocker,true);
      if(clash&&zoom>1){
        const list=clash.zone.vertices,mean=i=>list.reduce((sum,v)=>sum+v[i],0)/list.length;
        cx=clash.spawn?.x??mean(0);cz=clash.spawn?.z??mean(1);draw();
      }
      return;
    }
    if(!history.length) return;
    const byName=Object.fromEntries(spawnTypes().map(name=>[name,[]]));
    if(!npcMode()) for(const p of sites) (byName[p.species]??=[]).push([p.x,p.z]);
    saving=true;controls();
    try{
      saved=await api(endpoint+(npcMode()?"/npcs":gateMode()?"/teleports":safeMode()?"/safe":resources()?"/resources":"/save"),{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify(npcMode()?{revision:saved.revision,sites:sites.map(({id,species,x,z,height,yaw})=>({id,key:species,x,z,height,yaw}))}:gateMode()?{revision:saved.revision,gates,links}:safeMode()?{revision:saved.revision,areas:encodeAreas()}:{revision:saved.revision,sites:byName,paint,settings,areas:encodeAreas()})});
      layers[category]=saved;restore(saved);draw();message(npcMode()?"NPCs saved.":gateMode()?"Teleports saved. They work now.":safeMode()?"Safe zones saved. They are active now.":resources()?"Resources saved.":"Saved. Population updated.");
    }catch(e){message(e.message,true);}
    finally{saving=false;controls();}
  };
  window.addEventListener("beforeunload",e=>{if(history.length){e.preventDefault();e.returnValue=true;}});

  function prepare(map){
    step=map.step/1000;
    let right=-Infinity,bottom=-Infinity,low=Infinity,high=-Infinity;
    left=top=Infinity;
    heights.clear();candidates.clear();extraGround.clear();
    for(const [x,z,h,valid] of map.cells){
      const a=Math.floor(x/map.step), b=Math.floor(z/map.step);
      left=Math.min(left,a); top=Math.min(top,b);
      right=Math.max(right,a); bottom=Math.max(bottom,b);
      low=Math.min(low,h); high=Math.max(high,h);
      const key=a+","+b;
      if(valid) (valid===2?extraGround:candidates).set(key,{x:x/1000,z:z/1000,height:h/1000});
      if(!heights.has(key)) heights.set(key,[]);
      heights.get(key).push(h/1000);
    }
    land.width=right-left+1; land.height=bottom-top+1;
    const brush=land.getContext("2d");
    for(const [key,levels] of heights){
      const [x,z]=key.split(",").map(Number);
      const t=(Math.max(...levels)*1000-low)/Math.max(1,high-low);
      brush.fillStyle=`hsl(${83-t*46} 32% ${27+38*t}%)`;
      brush.fillRect(x-left,z-top,1,1);
    }
    loadPicture(region);
    monsterNames=map.monsterNames||{};
    roster=map.roster||{maps:{},monsters:{}};
    layers={layout:map.layout,safe:map.safe||{areas:[],sites:[]},resources:map.resources,npcs:map.npcs,teleports:map.teleports};
    chooseLayer();
    fit();
  }
  function chooseLayer(){
    category=$("category").value;
    for(const [key,p] of extraGround) {
      if(resources()) candidates.set(key,p);
      else candidates.delete(key);
    }
    tool="pan";
    $("npcTools").hidden=!npcMode();
    $("safeTools").hidden=$("safeHelp").hidden=!safeMode();
    $("species").hidden=$("typeLabel").hidden=$("siteToggle").hidden=safeMode()||gateMode();
    $("gateTools").hidden=$("gateHelp").hidden=!gateMode();
    if(gateMode())$("showGates").checked=true;
    if(areaToggles[category])$(areaToggles[category]).checked=true;
    $("siteLabel").textContent=npcMode()?"NPCs":"Possible spawn points";
    $("typeLabel").textContent=npcMode()?"NPC":resources()?"Resource type":"Monster type";
    $("showSites").checked=true;
    $("scatter").hidden=$("clearArea").hidden=$("monsterHelp").hidden=category!=="layout";
    $("resourceHelp").hidden=!resources();
    $("inspect").textContent="Select a marker or a patch of ground.";
    if(!layers[category])return;
    saved=layers[category];restore(saved);
    if(carried){
      /* The draft started on another map. */
      if(gateMode()&&carried.revision===saved.revision){({gates,links}=carried);history.push(...carried.history);}
      else message("Teleports changed meanwhile. Your unsaved edits are gone.",true);
      carried=null;
    }
    if(chosen&&gateOf(chosen)?.region!==region)chosen=null;
    populateTypes();
    $("zoneType").replaceChildren(new Option("Choose a type…",""));
    if(!npcMode()&&!safeMode()&&!gateMode())for(const option of $("species").options)if(option.value)$("zoneType").add(new Option(option.text,option.value));
    controls();
    draw();
  }
  $("category").onchange=()=>{
    if(saving||drag||!step||(history.length&&!confirm("Discard unsaved edits before switching layers?"))){
      $("category").value=category;return;
    }
    chooseLayer();
  };

  function fit(){
    zoom=1;
    cx=(left+land.width/2)*step;
    cz=(top+land.height/2)*step;
    draw();
  }
  function ground(p){
    const levels=heights.get(Math.floor(p.x/step)+","+Math.floor(p.z/step));
    return levels ? "Walkable · H "+levels.map(fixed).join(" / ")+" m" : "Outside walkable area";
  }
  function describe(p){
    if(!p.kind) return position(p)+"\n"+ground(p);
    const title=p.name||titleOf(p.species);
    const target=actors.find(a=>a.kind==="player" && a.id===p.target);
    return title+"\n"+(p.kind==="site"?(npcMode()?"NPC":"Spawn site"):label(p.kind))+" #"+p.id+
      (p.kind==="site"&&ringed(p)?"\nUnused: in the safe ring of a teleport":"")+
      "\n"+position(p)+"\nHeight "+fixed(p.height)+" m"+
      (p.kind==="resource"?"\nHealth "+p.hp:"")+
      (p.target?"\nTarget "+(target?.name||"#"+p.target):"");
  }
  function draw(){
    if(!step||!panel.open||!width) return;
    scale=zoom*Math.min((width-34)/land.width,(height-60)/land.height)/step;
    ctx.clearRect(0,0,width,height);
    const photo=pictures[region]?.ready&&$("showPicture").checked;
    if(photo){
      const [x,z]=photoCorner[region]||[-126,-126];
      ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality="high";
      ctx.drawImage(pictures[region].image,xScreen(x),yScreen(z),252*scale,252*scale);
    }
    ctx.imageSmoothingEnabled=false;
    ctx.globalAlpha=photo ? .5 : 1;
    if($("showGround").checked||!photo&&$("showPicture").checked)
      ctx.drawImage(land,xScreen(left*step),yScreen(top*step),land.width*step*scale,land.height*step*scale);
    ctx.globalAlpha=1;
    const interval=scale<12?10:scale<35?5:1;
    ctx.strokeStyle="#c9eee41a";ctx.lineWidth=1;ctx.beginPath();
    for(let x=xScreen(Math.ceil(world(0,0).x/interval)*interval);x<width;x+=interval*scale){
      ctx.moveTo(x,0);ctx.lineTo(x,height);
    }
    for(let y=yScreen(Math.ceil(world(0,0).z/interval)*interval);y<height;y+=interval*scale){
      ctx.moveTo(0,y);ctx.lineTo(width,y);
    }
    ctx.stroke();
    ctx.fillStyle="#f4efce";ctx.font="12px system-ui";
    ctx.fillText("↑ N",width-40,25);
    ctx.fillText(interval+" m",width-57,height-25);
    ctx.fillRect(width-22-interval*scale,height-18,interval*scale,2);
    const filter=$("species").value;
    territory();drawAreas();
    visible=[];
    const tight=crowded();
    for(const [kind,toggle,count,color,r] of [
      ["site","showSites","numSites","#ffd076",6],
      ["monster","showMobs","numMobs","#ff655e",4],
      ["wood","showWood","numWood","#53edac",5],
      ["ore","showOre","numOre","#ff9833",5],
      ["chest","showChests","numChests","#ffffff",5],
      ["player","showPlayers","numPlayers","#56baff",6]]){
      const list=(kind==="site"?sites:actors).filter(p=>(p.kind==="resource"?p.species:p.kind)===kind&&(!filter||!p.species||p.species===filter||filter==="chest"&&isChest(p.species)));
      $(count).textContent=list.length;
      if(!$(toggle).checked) continue;
      for(const p of list){
        const x=xScreen(p.x), y=yScreen(p.z);
        visible.push(p);
        ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
        ctx.strokeStyle="#101521";ctx.lineWidth=kind==="site"?3.5:2;ctx.stroke();
        if(kind==="site"&&npcMode()){
          ctx.fillStyle=scenery(p.species)?"#54e1cd":color;ctx.fill();
          ctx.save();ctx.translate(x,y);ctx.rotate(-p.yaw*Math.PI/180);
          ctx.beginPath();ctx.moveTo(-5,7);ctx.lineTo(0,17);ctx.lineTo(5,7);ctx.closePath();
          ctx.strokeStyle="#291509";ctx.lineWidth=2;ctx.stroke();ctx.fill();ctx.restore();
        }else if(kind==="site"){ctx.strokeStyle=(!allowed(p)||!candidates.has(keyOf(p))||tight.has(p))?"#ff63ac":ringed(p)?"#8d8579":p.area?zoneColor(p.area):color;ctx.lineWidth=1.8;ctx.stroke();}
        else{ctx.fillStyle=color;ctx.fill();}
      }
    }
    if(npcMode()&&picked()&&document.activeElement!==$("yaw")) $("yaw").value=Math.round(picked().yaw);
    if(!selection) $("inspect").textContent=gateMode()?(gateOf(chosen)?describeGate(gateOf(chosen)):"Select a diamond to connect, move or delete a teleport."):safeMode()?"Click a green zone to edit or delete it.":npcMode()?"Select an NPC to move, rotate or delete it.":"Select a gold ring to edit or delete a spawn point.";
    if(selection){
      const p=selection.kind?visible.find(v=>v.kind===selection.kind&&v.id===selection.id):selection;
      $("inspect").textContent=p?describe(p):"Selection hidden or no longer active.";
      if(p){
        ctx.beginPath();ctx.arc(xScreen(p.x),yScreen(p.z),11,0,Math.PI*2);
        ctx.strokeStyle="white";ctx.lineWidth=2;ctx.stroke();
      }
    }
  }

  function resize(){
    width=canvas.clientWidth; height=canvas.clientHeight;
    const ratio=window.devicePixelRatio||1;
    canvas.width=width*ratio;canvas.height=height*ratio;
    ctx.setTransform(ratio,0,0,ratio,0,0);draw();
  }
  function magnify(factor,u=width/2,v=height/2){
    if(!step) return;
    const p=world(u,v), old=zoom;
    zoom=Math.max(1,Math.min(16,zoom*factor));
    cx=p.x+(cx-p.x)*old/zoom;cz=p.z+(cz-p.z)*old/zoom;
    draw();
  }
  canvas.onwheel=e=>{e.preventDefault();magnify(e.deltaY<0?1.25:.8,...pointer(e));};
  canvas.onpointerdown=e=>{
    if(!step||!e.isPrimary||saving||e.button!==0) return;
    canvas.focus({preventScroll:true});
    canvas.setPointerCapture(e.pointerId);
    drag={x:e.clientX,y:e.clientY,cx,cz,moved:false};
    const p=world(...pointer(e));
    if(mode()==="polygon"){drag=null;polygonClick(p);return;}
    if(gateMode()){grabGate(p);return;}
    if(safeMode()){
      if((mode()==="move"||mode()==="remove")&&areasShown())grabZone(p);
      return;
    }
    if(mode()==="add"||mode()==="remove"){
      drag=null;
      if(mode()==="add"){
        const cell=groundCell(p,species());
        if(!species()) return controls("Select a type first.");
        const service=npcMode()&&species().startsWith("service_");
        if(service&&sites.some(p=>p.species===species())) return controls("That service is already here. Use Move NPC.");
        if(!cell||!inside(cell,paint[species()])||sites.some(q=>close(cell,q)))
          return controls(npcMode()?"Choose walkable ground at least 1 m from other NPCs.":"Choose clear ground inside the territory, over 2 m from other sites.");
        if(ringed(cell))return controls("Monsters cannot spawn in the safe ring of a teleport.");
        checkpoint();
        selection={...cell,species:species(),kind:"site",id:service?Number(species().slice(8)):++serial,yaw:Number($("yaw").value)};
        sites.push(selection);
      }else{
        const dist=q=>Math.hypot(q.x-p.x,q.z-p.z)*scale;
        const site=visible.filter(q=>q.kind==="site"&&dist(q)<10).sort((a,b)=>dist(a)-dist(b))[0];
        if(!site) return controls("Click a gold ring.");
        return deletePlacement(site);
      }
      controls();draw();return;
    }
    if(mode()==="paint"&&species()){
      checkpoint();drag.name=species();stamp(p);controls();draw();
    }else if(mode()==="move"){
      const d=q=>Math.hypot(q.x-p.x,q.z-p.z)*scale;
      drag.site=visible.filter(q=>q.kind==="site"&&d(q)<11).sort((a,b)=>d(a)-d(b))[0];
      if(drag.site){selection=drag.site;draw();}
    }
  };
  canvas.onpointermove=e=>{
    if(!step) return;
    hover=world(...pointer(e));
    if(drag?.name){stamp(hover);draw();return;}
    if(drag?.gate){dragGate(e);return;}
    if(drag?.zone){
      if(!drag.moved){
        if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<=3)return;
        checkpoint();drag.moved=true;
        // A new corner starts at the small dot between two corners.
        if(drag.insert!==undefined){
          drag.shape.splice(drag.insert,0,[drag.from.x,drag.from.z]);drag.corner=drag.insert;
        }
      }
      const dx=hover.x-drag.from.x,dz=hover.z-drag.from.z;
      drag.zone.vertices=drag.shape.map(([x,z],i)=>drag.corner===undefined||drag.corner===i?[+(x+dx).toFixed(3),+(z+dz).toFixed(3)]:[x,z]);
      controls();draw();return;
    }
    if(drag?.site){
      if(!drag.moved){checkpoint();drag.moved=true;}
      Object.assign(drag.site,groundCell(hover,drag.site.species)||hover);
      controls();draw();return;
    }
    if(mode()==="paint"||mode()==="polygon") draw();
    if(drag){
      const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
      if(Math.hypot(dx,dy)>3) drag.moved=true;
      if(drag.moved){cx=drag.cx-dx/scale;cz=drag.cz-dy/scale;draw();}
    }
    const p=world(...pointer(e));
    $("coords").textContent=position(p)+" · "+ground(p);
  };
  /* Move: take a corner, a new corner or the whole zone. Delete: drop one. */
  function grabZone(p){
    const order=activeArea?[activeArea,...areas.filter(a=>a!==activeArea)]:areas;
    let zone,corner=-1,insert=-1;
    for(const a of order){
      corner=roomy(a)?nearest(a.vertices,p,10):-1;
      if(corner<0&&a===activeArea&&roomy(a)&&mode()==="move"&&a.vertices.length<128)insert=nearest(middles(a.vertices),p,8);
      if(corner>=0||insert>=0||contains(a.vertices,p)){zone=a;break;}
    }
    if(!zone)return;
    if(mode()==="remove"){
      drag=null;checkpoint();
      if(corner>=0&&zone.vertices.length>3){zone.vertices=zone.vertices.filter((_,i)=>i!==corner);showArea(zone);}
      else{areas=areas.filter(a=>a!==zone);showArea(null);}
      controls();draw();return;
    }
    showArea(zone);
    Object.assign(drag,{zone,from:p,shape:structuredClone(zone.vertices)});
    if(corner>=0)drag.corner=corner;
    else if(insert>=0)drag.insert=insert+1;
    controls();draw();
  }
  /* Teleport editing. */
  const nearGate=(p,part,reach=12)=>{
    const gap=g=>Math.hypot(g[part][0]-p.x,g[part][2]-p.z)*scale;
    return gatesHere().filter(g=>gap(g)<reach).sort((a,b)=>gap(a)-gap(b))[0];
  };
  const isFixed=g=>layers.teleports.fixed.includes(g.id);
  const spotOf=cell=>[cell.x,cell.height,cell.z].map(v=>+v.toFixed(3));
  /* The closest free ground at about this height. */
  function groundNear(x,z,height,reach=3){
    let best=null,near=Infinity;
    for(let u=x-reach;u<=x+reach;u+=step)for(let v=z-reach;v<=z+reach;v+=step){
      const cell=flatCell({x:u,z:v});
      if(!cell||Math.abs(cell.height-height)>2)continue;
      const gap=Math.hypot(cell.x-x,cell.z-z);
      if(gap<near){near=gap;best=cell;}
    }
    return best;
  }
  function gateProblem(){
    const old=new Map(saved.gates.map(g=>[g.id,JSON.stringify(g)]));
    for(const g of gatesHere()){
      if(old.get(g.id)===JSON.stringify(g))continue;
      if(![g.position,g.approach].every(([x,,z])=>heights.has(keyOf({x,z}))))return "Place teleports and arrival spots on walkable ground.";
      if(gateGap(g.position,g.approach)>8)return "Keep the arrival spot within 8 m of its teleport.";
      if(gatesHere().some(o=>o!==g&&gateGap(o.position,g.position)<5))return "Keep teleports at least 5 m apart.";
    }
    return "";
  }
  function deleteGate(g){
    if(!g||saving)return;
    if(g.hub)return controls("Travel gates can be moved, but not deleted.");
    const partner=partnerOf(g);
    checkpoint();
    links=links.filter(l=>!l.includes(g.id));gates=gates.filter(o=>o!==g);
    if(chosen===g.id)chosen=null;
    controls("Teleport deleted."+(partner?" Its other end on "+titles[partner.region]+" is no longer connected.":"")+" Undo or save changes.");draw();
  }
  function grabGate(p){
    const target=nearGate(p,"position");
    if(mode()==="add"){
      drag=null;
      const cell=flatCell(p);
      if(!cell)return controls("Choose walkable ground without a bridge or floor above it.");
      const arrival=groundNear(cell.x,cell.z+3,cell.height)||cell;
      let n=1;
      while(gateOf(region+"_t"+n))n++;
      checkpoint();
      gates.push({id:region+"_t"+n,region,position:spotOf(cell),approach:spotOf(arrival)});
      const error=gateProblem();
      if(error){rollback();controls(error);draw();return;}
      chosen=region+"_t"+n;tool="pan";
      controls("Teleport placed. Choose where it leads in the right panel.");draw();
    }else if(mode()==="remove"){
      drag=null;
      target?deleteGate(target):controls("Click a diamond.");
    }else if(mode()==="move"){
      const arrival=nearGate(p,"approach",9);
      const part=arrival&&(!target||arrival.id===chosen&&target.id!==chosen)?"approach":"position";
      const g=part==="approach"?arrival:target;
      if(!g)return;
      chosen=g.id;
      if(isFixed(g)){drag=null;controls("This travel gate is part of the scenery and cannot move.");draw();return;}
      Object.assign(drag,{gate:g.id,part});controls();draw();
    }
  }
  function dragGate(e){
    if(!drag.moved){
      if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<=3)return;
      checkpoint();drag.moved=true;
      const g=gateOf(drag.gate);
      drag.offset=g.approach.map((v,i)=>v-g.position[i]);
    }
    const g=gateOf(drag.gate),cell=flatCell(hover);
    g[drag.part]=cell?spotOf(cell):[hover.x,g[drag.part][1],hover.z];
    if(drag.part==="position"){
      const [x,y,z]=g.position.map((v,i)=>v+drag.offset[i]);
      const spot=groundNear(x,z,y)||cell;
      g.approach=spot?spotOf(spot):[x,y,z];
    }
    controls();draw();
  }
  function connect(g,other){
    checkpoint();
    const left=[partnerOf(g),other&&partnerOf(other)].filter(o=>o&&o.id!==other?.id&&o.id!==g.id);
    links=links.filter(l=>!l.includes(g.id)&&!(other&&l.includes(other.id)));
    if(other)links.push([g.id,other.id]);
    const loose=left.map(o=>titles[o.region]).join(" and ");
    controls((other?"Connected to "+titles[other.region]+".":"Disconnected.")+(loose?" The old end on "+loose+" is no longer connected.":"")+" Undo or save changes.");draw();
  }
  function describeGate(g){
    const partner=partnerOf(g);
    return gateText(g)+"\nTeleport "+position({x:g.position[0],z:g.position[2]})+"\nArrival "+position({x:g.approach[0],z:g.approach[2]})+
      (g.hub?"\nOpens the list of maps":partner?"\nOther end "+position({x:partner.position[0],z:partner.position[2]}):"\nPlayers cannot see it until it is connected");
  }
  function gatePanel(){
    if(!gateMode()||!step)return;
    const g=chosen&&gateOf(chosen),partner=g&&partnerOf(g),list=$("gateList");
    list.replaceChildren(...gatesHere().map(o=>{
      const item=document.createElement("li"),button=document.createElement("button");
      button.type="button";button.textContent=gateText(o);button.disabled=saving;
      button.setAttribute("aria-pressed",String(o===g));
      button.onclick=()=>{chosen=o.id;controls();draw();};
      item.append(button);return item;
    }));
    $("gateEdit").hidden=!g||!!g.hub;
    $("deleteGate").disabled=$("gateTarget").disabled=saving;
    $("followGate").hidden=!partner;
    if(!g||g.hub)return;
    const target=$("gateTarget");
    target.replaceChildren(new Option("Not connected",""));
    for(const place of Object.keys(titles)){
      const others=gates.filter(o=>o.region===place&&place!==region&&!o.hub);
      if(!others.length)continue;
      const group=document.createElement("optgroup");
      group.label=titles[place];
      for(const o of others){
        const end=partnerOf(o),at=" · X "+Math.round(o.position[0])+" Z "+Math.round(o.position[2]);
        group.append(new Option(titles[place]+at+(o===partner?"":end?" · now to "+titles[end.region]:" · free"),o.id));
      }
      target.append(group);
    }
    target.value=partner?.id||"";
  }
  $("gateTarget").onchange=()=>connect(gateOf(chosen),gateOf($("gateTarget").value));
  $("deleteGate").onclick=()=>deleteGate(gateOf(chosen));
  $("followGate").onclick=()=>{
    const partner=partnerOf(gateOf(chosen));
    if(!partner||saving||drag)return;
    chosen=partner.id;
    $("regionChoice").value=partner.region;$("regionChoice").onchange();
  };
  function drawGates(){
    $("numGates").textContent=gatesHere().length;
    for(const g of gatesHere()){
      const live=g.hub||partnerOf(g),u=xScreen(g.position[0]),v=yScreen(g.position[2]);
      const picked=gateMode()&&g.id===chosen,tint=live?"#b79bff":"#9c958c";
      if(gateMode()){
        const a=xScreen(g.approach[0]),b=yScreen(g.approach[2]);
        ctx.strokeStyle=tint;ctx.lineWidth=1.5;ctx.setLineDash([3,3]);
        ctx.beginPath();ctx.moveTo(u,v);ctx.lineTo(a,b);ctx.stroke();ctx.setLineDash([]);
        ctx.beginPath();ctx.arc(a,b,4,0,Math.PI*2);ctx.fillStyle="#1b1428";ctx.fill();ctx.stroke();
      }
      const size=picked?14:11;
      ctx.save();ctx.translate(u,v);ctx.rotate(Math.PI/4);
      ctx.fillStyle=tint;ctx.strokeStyle=picked?"white":"#1b1428";ctx.lineWidth=2;
      ctx.fillRect(-size/2,-size/2,size,size);ctx.strokeRect(-size/2,-size/2,size,size);ctx.restore();
      const text=gateText(g);
      ctx.fillStyle="#1b1428cc";ctx.fillRect(u+11,v-9,ctx.measureText(text).width+8,18);
      ctx.fillStyle="#e6dcff";ctx.fillText(text,u+15,v+4);
    }
  }
  /* Pictures of the maps from straight above. scripts/world_chart.gd has the same corners. */
  const pictures={},photoCorner={ruins2:[-126,-149]};
  function loadPicture(id){
    if(pictures[id])return;
    const image=new Image();
    pictures[id]={image,ready:false};
    image.onload=()=>{pictures[id].ready=true;draw();};
    image.src="/admin/maps/"+id+".jpg";
  }
  for(const id of ["showPicture","showGround"]){
    const kept=localStorage.getItem("map."+id);
    if(kept!==null)$(id).checked=kept==="true";
    $(id).addEventListener("change",()=>localStorage.setItem("map."+id,$(id).checked));
  }
  /* The outline around the gate and arrival point of one teleport. */
  function gateOutline(points,radius){
    const sides=16,reach=radius/Math.cos(Math.PI/sides);
    const ring=points.flatMap(([x,z])=>Array.from({length:sides},(_,i)=>{
      const t=(i+.5)*2*Math.PI/sides;return [+(x+reach*Math.cos(t)).toFixed(3),+(z+reach*Math.sin(t)).toFixed(3)];
    })).sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
    const half=list=>{
      const hull=[];
      for(const p of list){
        while(hull.length>1){
          const [a,b]=hull.slice(-2);
          if((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])>1e-9)break;
          hull.pop();
        }
        hull.push(p);
      }
      return hull.slice(0,-1);
    };
    return [...half(ring),...half([...ring].reverse())];
  }
  $("safeGates").onclick=()=>{
    const radius=$("gateRadius").valueAsNumber;
    if(saving||drag||outline.length)return;
    if(!Number.isFinite(radius)||radius<1||radius>50)return controls("Use a distance from 1 to 50 m.");
    const added=[];
    for(const gate of teleports()){
      const covered=gate.points.every(([x,z])=>[...areas,...added].some(a=>contains(a.vertices,{x,z})));
      if(!covered)added.push({id:nextArea+added.length,vertices:gateOutline(gate.points,radius)});
    }
    if(!added.length)return controls("Every teleport on this map is already inside a safe zone.");
    if(areas.length+added.length>128)return controls("128 safe zones per map.");
    checkpoint();
    areas.push(...added);nextArea+=added.length;tool="move";$("showSafe").checked=true;
    showArea(added[0]);controls();draw();
  };
  canvas.onpointerup=e=>{
    if(drag?.zone){drag=null;controls();draw();return;}
    if(drag?.gate){
      const error=drag.moved&&gateProblem();
      drag=null;
      if(error){rollback();message(error,true);}
      controls();draw();return;
    }
    if(gateMode()&&drag&&!drag.moved){
      drag=null;chosen=nearGate(world(...pointer(e)),"position")?.id||null;
      controls();draw();return;
    }
    if(drag?.name||drag?.site){
      const reject=drag.site&&drag.moved&&(!groundCell(drag.site,drag.site.species)||
        !allowed(drag.site)||sites.some(q=>q!==drag.site&&close(drag.site,q)));
      drag=null;
      if(reject){rollback();message(npcMode()?"Choose walkable ground at least 1 m from other NPCs.":"Invalid drop. Choose clear ground inside the territory, over 2 m from other sites.",true);}
      controls();draw();return;
    }
    if(drag&&!drag.moved){
      const [x,y]=pointer(e);
      const distance=p=>Math.hypot(xScreen(p.x)-x,yScreen(p.z)-y);
      const near=visible.filter(p=>distance(p)<10).sort((a,b)=>
        Number(b.kind==="site")-Number(a.kind==="site")||distance(a)-distance(b));
      const prev=near.findIndex(p=>p.kind===selection?.kind&&p.id===selection.id);
      selection=near.length?near[(prev+1)%near.length]:world(x,y);
      const hits=!areasShown()?[]:areas.filter(a=>contains(a.vertices,world(x,y)));
      if(selection.kind==="site"&&selection.area)showArea(areas.find(a=>a.id===selection.area));
      else if(hits.length&&selection.kind!=="site")showArea(hits[(hits.indexOf(activeArea)+1)%hits.length]);
      else showArea(null);
      drag=null;controls();draw();return;
    }
    drag=null;
  };
  canvas.onlostpointercapture=()=>{
    if(drag?.name||((drag?.site||drag?.zone||drag?.gate)&&drag.moved)){rollback();showArea(null);}
    if(drag){drag=null;controls();draw();}
  };
  canvas.onpointerleave=()=>{hover=null;draw();};
  canvas.onkeydown=e=>{
    if(!step) return;
    switch(e.key){
      case "Delete":gateMode()?deleteGate(gateOf(chosen)):safeMode()?$("deleteZone").onclick():deletePlacement(picked());break;
      case "Backspace":if(tool!=="polygon")return;outline.pop();controls();break;
      case "Escape":chosen=null;showArea(null);tool="pan";selection=null;controls();break;
      case "Home":fit();break;
      case "+":case "=":magnify(1.4);break;
      case "-":magnify(1/1.4);break;
      case "ArrowUp":cz-=45/scale;break;
      case "ArrowDown":cz+=45/scale;break;
      case "ArrowLeft":cx-=45/scale;break;
      case "ArrowRight":cx+=45/scale;break;
      default:return;
    }
    e.preventDefault();draw();
  };
  $("closer").onclick=()=>magnify(1.4);
  $("farther").onclick=()=>magnify(1/1.4);
  $("fit").onclick=fit;
  panel.onchange=()=>{
    if(["move","add","remove"].includes(mode())) $("showSites").checked=true;
    controls();draw();
  };
  controls();
  new ResizeObserver(resize).observe(canvas);

  $("regionChoice").onchange=()=>{
    const choice=$("regionChoice");
    const draft=gateMode()&&history.length;
    if(saving||drag||(history.length&&!draft&&!confirm("Discard unsaved changes to "+titles[region]+"?"))){
      choice.value=region;return;
    }
    /* Both ends of a teleport can be edited before saving. */
    if(draft)carried={gates,links,history:[...history],revision:saved.revision};
    stopPreview();gallery(false);areas=[];showArea(null);
    region=choice.value;
    endpoint="/api/world/"+region;
    step=null;lastTick=-1;actors=[];visible=[];sites=[];settings={};paint={};history.length=0;
    selection=hover=null;
    $("species").length=1;tool="pan";
    $("inspect").textContent="Select a marker or a patch of ground.";
    $("coords").textContent="Move over the map to inspect terrain";
    for(const id of ["numMobs","numSites","numPlayers","numWood","numOre","numChests"]) $(id).textContent="–";
    ctx.clearRect(0,0,width,height);
    controls();update();
  };
  async function update(){
    clearTimeout(timer);
    if(!panel.open||document.hidden||busy) return;
    busy=true;
    const requested=endpoint;
    $("regionName").textContent=titles[region];
    canvas.setAttribute("aria-label",titles[region]+" navigation map");
    try{
      if(!$("regionChoice").length){
        for(const id of await api("/api/world/regions")) $("regionChoice").add(new Option(titles[id]||id,id));
        $("regionChoice").value=region;
        $("category").disabled=saving||!step;
    $("regionChoice").disabled=false;
      }
      const data=await api(requested+"/live");
      if(requested!==endpoint) return;
      if(!step||(data.tick<lastTick&&!history.length&&!saving)) {
        const map=await api(requested);
        if(requested!==endpoint) return;
        prepare(map);
      }
      lastTick=data.tick;
      actors=data.actors.map(a=>a.kind==="monster"&&isChest(a.species)?{...a,kind:"chest"}:a);
      draw();
      $("mapTime").textContent=($("auto").checked?"Live":"Paused")+" · Tick "+lastTick;
    }catch(error){
      $("mapTime").textContent="Offline · "+error.message;
    }finally{
      busy=false;
      if(requested!==endpoint) update();
      else if(panel.open&&!document.hidden&&$("auto").checked) timer=setTimeout(update,500);
    }
  }
  /* The Monsters page changed spawn areas of a map. */
  window.addEventListener("spawnchange",event=>{
    if(event.detail!==region||!step)return;
    if(history.length||saving)return controls("Spawn areas of this map changed on the Monsters page. Discard your changes and reload before saving.");
    step=null;update();
  });
  panel.ontoggle=()=>{resize();update();};
  if(panel.open){resize();update();}
  $("refresh").addEventListener("click",update);
  $("auto").addEventListener("change",update);
  document.addEventListener("visibilitychange",update);
})();
