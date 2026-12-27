"use strict";
/* Monster gear page: pick a monster, dress it like a player, set its health. */
(()=>{
  const slotNames={main_hand:"Main hand",off_hand:"Off hand",helmet:"Head",neck:"Neck",chest:"Chest",legs:"Legs",boots:"Boots",ring:"Ring",ring2:"Ring 2"};
  const columns={gearLeft:["helmet","chest","legs","boots"],gearRight:["neck","ring","ring2","off_hand"],gearBottom:["main_hand"]};
  const kind=slot=>slot==="ring2"?"ring":slot;
  const drafts=new Map();
  let data=null,current="",slot="main_hand",stats=null,ticket=0,saving=false,problem="";

  const monster=()=>data?.monsters.find(m=>m.species===current);
  const copy=row=>({...row,gear:{...row.gear}});
  const draft=()=>drafts.get(current)||monster()?.row;
  const same=(a,b)=>a.map===b.map&&a.tier===b.tier&&a.health===b.health&&
    Object.keys({...a.gear,...b.gear}).every(key=>a.gear[key]===b.gear[key]);
  const mapName=key=>data.maps[key]?.name||label(key);
  const split=name=>{const at=name.lastIndexOf("_t");return {key:name.slice(0,at),tier:Number(name.slice(at+2))}};
  const itemOf=name=>{const {key,tier}=split(name);return itemIndex.get(key+":"+tier)};
  const icon=item=>"/admin/items/"+encodeURIComponent(item.icon)+"?v=2";
  const node=(tag,className,text)=>{const e=document.createElement(tag);if(className)e.className=className;if(text!=null)e.textContent=text;return e};
  const badge=tier=>node("b","tier tier"+tier,"T"+tier);

  /* A map of tier N holds N and N+1, very few N+2. Bosses are N+2. */
  function advice(m,row){
    const base=data.maps[row.map]?.tier||1,notes=[];
    const top=Math.min(6,base+2);
    if(m.row.rank==="boss"){
      if(m.species!=="black_dragon"&&row.tier!==top)notes.push(`Bosses on a T${base} map should be T${top}.`);
    }else if(row.tier<base||row.tier>top)notes.push(`${mapName(row.map)} is a T${base} map. It should hold T${base} to T${top} monsters.`);
    else if(row.tier===base+2)notes.push(`T${row.tier} is the strongest tier for this map. Keep these rare.`);
    const off=Object.values(row.gear).filter(name=>split(name).tier!==row.tier).length;
    if(off)notes.push(`${off} worn item${off>1?"s are":" is"} not T${row.tier}.`);
    const away=Object.keys(m.placed).filter(region=>region!==row.map);
    if(away.length)notes.push(`Also has spawn points on ${away.map(mapName).join(", ")}.`);
    if(m.survival)notes.push("Also fights in the survival arena, so changes here affect that mode.");
    if(m.species==="black_dragon")notes.push("The raid needs 10 living attackers for the last 10% of its health.");
    return notes;
  }

  function list(){
    const text=$("mgSearch").value.trim().toLowerCase(),only=$("mgMap").value,box=$("mgList");
    box.replaceChildren();
    for(const [map,info] of Object.entries(data.maps)){
      if(only&&only!==map)continue;
      const rows=data.monsters.filter(m=>m.row.map===map&&(!text||(m.name+" "+m.species).toLowerCase().includes(text)))
        .sort((a,b)=>(b.row.rank==="boss")-(a.row.rank==="boss")||a.row.tier-b.row.tier||a.name.localeCompare(b.name));
      if(!rows.length)continue;
      const title=node("h3","",info.name+" ");title.append(node("small","","T"+info.tier+" map"));box.append(title);
      for(const m of rows){
        const button=node("button","mgRow");button.type="button";
        button.setAttribute("aria-pressed",String(m.species===current));
        const image=node("img");image.loading="lazy";image.alt="";image.src="/admin/monsters/"+encodeURIComponent(m.species)+".webp";
        const name=node("span","",m.name+(drafts.has(m.species)?" •":""));
        if(m.row.rank==="boss")name.append(node("small","boss","Boss"));
        button.append(image,name,badge((drafts.get(m.species)||m.row).tier));
        button.onclick=()=>choose(m.species);
        box.append(button);
      }
    }
    if(!box.children.length)box.append(node("p","","No monster matches."));
  }

  function choose(species){
    current=species;slot="main_hand";problem="";
    stats=monster().stats;
    list();sheet();
    if(drafts.has(species))preview();
  }

  function change(edit){
    const next=copy(draft());edit(next);
    if(same(next,monster().row))drafts.delete(current);else drafts.set(current,next);
    list();sheet();preview();
  }

  function sheet(){
    const m=monster();$("mgSheet").hidden=!m;$("mgPicker").hidden=!m;$("mgEmpty").hidden=!!m;
    if(!m)return;
    const row=draft();
    $("mgName").replaceChildren(m.name+" ",badge(row.tier));
    $("mgWhere").textContent=(m.row.rank==="boss"?"Boss of ":"Belongs on ")+mapName(row.map)+` · ${m.live} alive now`;
    $("mgPortrait").src="/admin/monsters/"+encodeURIComponent(m.species)+".webp";
    for(const [id,slots] of Object.entries(columns)){
      $(id).replaceChildren(...slots.map(name=>{
        const button=node("button","gearSlot");button.type="button";
        const item=row.gear[name]&&itemOf(row.gear[name]);
        button.setAttribute("aria-pressed",String(slot===name));
        button.title=slotNames[name]+": "+(item?item.name:row.gear[name]||"empty");
        button.setAttribute("aria-label",button.title);
        if(item){const image=node("img");image.alt="";image.src=icon(item);button.append(image,badge(item.tier))}
        else button.append(node("span","",slotNames[name]));
        button.onclick=()=>{slot=name;sheet()};
        return button;
      }));
    }
    for(const [id,value] of [["mgHome",row.map],["mgTier",row.tier],["mgHealth",row.health]])if(document.activeElement!==$(id)||id!=="mgHealth")$(id).value=value;
    $("mgNotes").replaceChildren(...advice(m,row).map(text=>node("li","",text)));
    $("mgNatural").textContent=m.natural?`Basic attack: ${m.natural.name}. It grows with the tier of the main hand weapon; the weapon also adds its skill.`:"Basic attack comes from the main hand weapon.";
    $("mgFury").hidden=m.row.rank!=="boss"||m.species==="black_dragon";
    showStats();picker();buttons();
  }

  function buttons(){
    const dirty=drafts.has(current);
    $("mgSave").disabled=saving||!dirty||!!problem;
    $("mgUndo").disabled=saving||!dirty;
    const e=$("mgFeedback");
    e.textContent=saving?"Saving…":problem||(dirty?"Unsaved changes":"Saved");
    e.classList.toggle("invalid",!!problem);
  }

  function showStats(){
    const base=monster().stats,s=stats||base,box=$("mgStats");
    const rows=[["Health",s.health,base.health],["Attack",s.attack,base.attack],["Skill power",s.skillPower,base.skillPower],
      ["Defense",s.defense,base.defense],["Combat speed",s.combatSpeed,base.combatSpeed,"%"],["Cooldowns",-s.cooldownReduction,-base.cooldownReduction,"%"],
      ["Move speed",s.moveBonus,base.moveBonus,"%"],["Area attack",s.novaPower,base.novaPower]];
    box.replaceChildren(...rows.filter(r=>r[1]||r[2]).map(([name,value,old,unit=""])=>{
      const card=node("div","card");card.append(node("b","",name));
      const number=node("span","",value.toLocaleString()+unit);
      if(value!==old)number.append(node("small","",` was ${old.toLocaleString()}${unit}`));
      card.append(number);return card;
    }));
    const skills=[s.basic&&{...s.basic,basic:true},...s.skills].filter(Boolean);
    $("mgSkills").replaceChildren(...skills.map(k=>node("li","",`${k.name} · ${k.power} power`+(k.basic?" · basic attack":` · every ${k.cooldownMs/1000}s`))));
  }

  function picker(){
    const m=monster(),row=draft(),text=$("mgFind").value.trim().toLowerCase(),box=$("mgItems");
    $("mgSlot").textContent=slotNames[slot];
    $("mgRemove").disabled=!row.gear[slot]||(slot==="main_hand"&&!m.natural);
    const options=items.filter(i=>i.editable&&i.slot===kind(slot)&&!("resource_type" in (i.stats||{}))&&(!text||i.name.toLowerCase().includes(text)||i.key.includes(text)));
    /* The expected tier comes first, then the closest tiers. */
    const tiers=[...new Set(options.map(i=>i.tier))].sort((a,b)=>Math.abs(a-row.tier)-Math.abs(b-row.tier)||b-a);
    box.replaceChildren();
    for(const tier of tiers){
      box.append(node("h3",tier===row.tier?"expected":"","Tier "+tier+(tier===row.tier?" · expected for this monster":"")));
      const grid=node("div","itemGrid");
      for(const i of options.filter(o=>o.tier===tier).sort((a,b)=>a.name.localeCompare(b.name))){
        const name=i.key+"_t"+i.tier,button=node("button","itemPick");button.type="button";
        button.setAttribute("aria-pressed",String(row.gear[slot]===name));
        const image=node("img");image.loading="lazy";image.alt="";image.src=icon(i);
        const gains=Object.entries(i.stats||{}).filter(([key,value])=>value&&key!=="max_hp"&&typeof value==="number").map(([key,value])=>`${label(key.replace("_percent",""))} ${value>0?"+":""}${value}${key.endsWith("percent")?"%":""}`).join(", ");
        const words=node("span","",i.name);words.append(node("small","",gains||"No monster stats"));
        button.append(image,words);
        button.onclick=()=>change(next=>next.gear[slot]=name);
        grid.append(button);
      }
      box.append(grid);
    }
    if(!tiers.length)box.append(node("p","","No item fits this search."));
  }

  const send=body=>api("/api/monster-gear",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  async function preview(){
    const request=++ticket,species=current;
    try{
      const answer=await send({revision:data.revision,species,preview:true,row:draft()});
      if(request!==ticket||species!==current)return;
      stats=answer.stats;problem="";
    }catch(error){if(request!==ticket||species!==current)return;problem=error.message}
    showStats();buttons();
  }
  async function save(){
    const species=current;saving=true;buttons();
    try{
      data=await send({revision:data.revision,species,row:draft()});
      drafts.delete(species);
      window.dispatchEvent(new CustomEvent("rosterchange",{detail:data}));
      message(monster().name+" saved. Living ones changed at once.");
      if(species===current)stats=monster().stats;
    }catch(error){message(error.message,true)}
    saving=false;list();sheet();
  }
  async function load(){
    try{
      if(!items.length)items=await api("/api/items");
      for(const i of items)itemIndex.set(i.key+":"+i.tier,i);
      data=await api("/api/monster-gear");
      const maps=Object.entries(data.maps),chosen=$("mgMap").value;
      $("mgMap").replaceChildren(new Option("All maps",""),...maps.map(([key,m])=>new Option(`${m.name} (T${m.tier})`,key)));
      $("mgMap").value=chosen;
      $("mgHome").replaceChildren(...maps.map(([key,m])=>new Option(`${m.name} (T${m.tier})`,key)));
      if(monster()&&!drafts.has(current))stats=monster().stats;
      list();sheet();
    }catch(error){message(error.message,true)}
  }

  $("mgSearch").oninput=$("mgMap").onchange=()=>{if(data)list()};
  $("mgFind").oninput=()=>picker();
  $("mgHome").onchange=e=>change(row=>row.map=e.target.value);
  $("mgTier").onchange=e=>change(row=>row.tier=Number(e.target.value));
  $("mgHealth").oninput=e=>{if(Number.isInteger(e.target.valueAsNumber)&&e.target.valueAsNumber>0)change(row=>row.health=e.target.valueAsNumber);else{problem="Health must be a whole number above 0.";++ticket;buttons()}};
  $("mgRemove").onclick=()=>change(row=>delete row.gear[slot]);
  $("mgUndo").onclick=()=>{drafts.delete(current);problem="";++ticket;stats=monster().stats;$("mgHealth").value=monster().row.health;list();sheet()};
  $("mgSave").onclick=save;
  const show=()=>{if(location.hash==="#monsters")load()};
  window.addEventListener("hashchange",show);
  window.addEventListener("beforeunload",event=>{if(drafts.size)event.preventDefault()});
  show();
})();
