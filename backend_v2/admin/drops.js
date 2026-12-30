"use strict";
/* Drops page: what every monster and chest gives, and where each ingredient comes from. */
(()=>{
  const own={}; // picture names of ordinary materials
  for(const [kind,keys] of Object.entries({wood:"scavenged_wood seasoned_wood treated_wood densified_wood tempered_wood primordial_wood",
    metal:"slag_metal smelted_metal purified_metal annealed_metal tempered_metal primordial_metal",
    knowledge:"knowledge_dust knowledge_fragment knowledge_shard knowledge_core ancient_knowledge primordial_knowledge"}))
    keys.split(" ").forEach((key,i)=>own[key]=kind+"_t"+(i+1));
  Object.assign(own,{wood_log:"logs",knowledge_essence:"essence",prism_shard:"delver_crystal",solar_thread:"whisper_thread"});
  const drafts=new Map();
  let data=null,roster=null,spawns={},current="",saving=false;

  const node=(tag,className,text)=>{const e=document.createElement(tag);if(className)e.className=className;if(text!=null)e.textContent=text;return e};
  const badge=tier=>node("b","tier tier"+tier,"T"+tier);
  const copy=value=>JSON.parse(JSON.stringify(value));
  const item=key=>data.items.find(i=>i.key===key)||{key,special:false,tier:1,gear:[]};
  const itemName=key=>key==="any_special"?"Any special ingredient":label(key);
  const picture=(key,lazy)=>{const e=node("img","drIcon");e.alt="";if(lazy)e.loading="lazy";
    if(key==="any_special")e.style.visibility="hidden";else e.src="/admin/items/"+encodeURIComponent((own[key]||key)+".png")+"?v=2";return e};
  const chest=key=>data.chests.includes(key);
  const monster=key=>roster.monsters.find(m=>m.species===key);
  const about=key=>chest(key)?{name:"Chest tier "+key.at(-1),tier:Number(key.at(-1)),boss:false}
    :{name:monster(key).name,tier:monster(key).row.tier,boss:monster(key).row.rank==="boss"};
  const maps=key=>Object.entries(spawns).filter(([,info])=>info.species[key]?.areas.some(area=>area.count>0)).map(([map])=>roster.maps[map]?.name||label(map));
  const table=()=>drafts.get(current)||data.tables[current];
  const dropTier=(row,key)=>item(row.item).special?Math.min(5,row.tier||about(key).tier):item(row.item).tier;
  const percent=value=>+value.toFixed(2)+"%";

  function change(edit){
    const next=copy(table());edit(next);
    if(JSON.stringify(next)===JSON.stringify(data.tables[current]))drafts.delete(current);else drafts.set(current,next);
    list();buttons();
  }

  function list(){
    const text=$("drSearch").value.trim().toLowerCase(),box=$("drList");
    const fits=key=>!text||(about(key).name+" "+key).toLowerCase().includes(text)||data.tables[key].items.some(row=>itemName(row.item).toLowerCase().includes(text));
    const keys=Object.keys(data.tables).filter(fits).sort((a,b)=>about(a).name.localeCompare(about(b).name));
    const groups=[1,2,3,4,5,6].map(tier=>["Tier "+tier,keys.filter(key=>!chest(key)&&!about(key).boss&&about(key).tier===tier)]);
    groups.push(["Bosses",keys.filter(key=>about(key).boss)],["Chests",keys.filter(chest)]);
    box.replaceChildren();
    for(const [title,rows] of groups){
      if(!rows.length)continue;
      box.append(node("h3","",title));
      for(const key of rows){
        const button=node("button","mgRow");button.type="button";button.setAttribute("aria-pressed",String(key===current));
        const image=node("img");image.loading="lazy";image.alt="";image.src="/admin/monsters/"+encodeURIComponent(key)+".webp";
        const name=node("span","",about(key).name+(drafts.has(key)?" •":""));
        if(!chest(key)&&!maps(key).length)name.append(node("small","drOff"," on no map"));
        button.append(image,name,badge(about(key).tier));button.onclick=()=>choose(key);box.append(button);
      }
    }
    if(!box.children.length)box.append(node("p","","Nothing matches."));
  }

  function overview(){
    const tiers=[1,2,3,4,5],line=(tag,cells)=>{const row=node("tr");row.append(...cells.map(cell=>{const c=node(tag);if(cell instanceof Node||typeof cell==="string")c.append(cell);return c}));return row};
    $("drTable").tHead.replaceChildren(line("th",["Ingredient","Gear",...tiers.map(badge)]));
    $("drTable").tBodies[0].replaceChildren(...data.items.filter(i=>i.special&&i.key!=="any_special").map(i=>{
      const name=node("span","drItemName");name.append(picture(i.key,true),itemName(i.key));
      const row=line("td",[name,i.gear.map(label).join(", ")]);
      for(const tier of tiers){
        const cell=node("td"),found=Object.entries(data.tables).flatMap(([key,t])=>t.items.filter(r=>r.item===i.key&&r.chance>0&&dropTier(r,key)===tier).map(r=>[key,r]));
        for(const [key,r] of found){
          const open=node("button","link"+(chest(key)||maps(key).length?"":" drOff"),about(key).name+" "+percent(r.chance));
          open.type="button";open.onclick=()=>choose(key);cell.append(open);
        }
        if(!found.some(([key])=>chest(key)||maps(key).length))cell.className="drNone";
        row.append(cell);
      }
      return row;
    }));
  }

  function choose(key){current=key;list();sheet()}

  function sheet(){
    $("drSheet").hidden=!current;$("drOverview").hidden=!!current;
    if(!current)return overview();
    const info=about(current),places=chest(current)?[]:maps(current);
    $("drName").replaceChildren(info.name+" ",badge(info.tier));
    $("drAbout").textContent=chest(current)?"Everybody near the open chest shares what is in it."
      :(info.boss?"Boss. ":"")+(places.length?"Lives on "+places.join(", ")+".":"On no map now. Add spawn points in the map editor.");
    $("drGearBox").hidden=!chest(current);
    $("drGold").value=table().gold;$("drGear").value=table().gear??0;
    rows();buttons();
  }

  function rows(){
    const number=(value,min,max,step,name,set)=>{
      const e=node("input");e.type="number";e.min=min;e.max=max;e.step=step;e.value=value;e.setAttribute("aria-label",name);
      e.oninput=()=>change(t=>set(t,e.value===""?null:e.valueAsNumber));return e;
    };
    $("drRows").tBodies[0].replaceChildren(...table().items.map((row,i)=>{
      const line=node("tr"),known=item(row.item),name=itemName(row.item);
      let tier=badge(known.tier||1);
      if(known.special){
        tier=node("select");tier.setAttribute("aria-label","Tier of "+name);
        tier.append(new Option(`Like the ${chest(current)?"chest":"monster"} (T${Math.min(5,about(current).tier)})`,""),...[1,2,3,4,5].map(t=>new Option("T"+t,t)));
        tier.value=row.tier||"";
        tier.onchange=()=>change(t=>{if(tier.value)t.items[i].tier=Number(tier.value);else delete t.items[i].tier});
      }
      const remove=node("button","","Remove");remove.type="button";remove.setAttribute("aria-label","Remove "+name);
      remove.onclick=()=>{change(t=>t.items.splice(i,1));rows()};
      const words=node("span","",name);
      if(known.gear?.length)words.append(node("small","","for "+known.gear.map(label).join(", ")));
      const cells=[picture(row.item),words,tier,number(row.chance,0,100,"any","Chance of "+name,(t,v)=>t.items[i].chance=v),
        number(row.min??1,1,99,1,"Least "+name,(t,v)=>t.items[i].min=v),number(row.max??1,1,99,1,"Most "+name,(t,v)=>t.items[i].max=v),remove];
      line.append(...cells.map(cell=>{const c=node("td");c.append(cell);return c}));return line;
    }));
  }

  function problem(){
    const t=table(),whole=(v,min,max)=>Number.isInteger(v)&&v>=min&&v<=max,share=v=>typeof v==="number"&&v>=0&&v<=100;
    if(!whole(t.gold,0,1000000))return "Gold must be a whole number.";
    if(chest(current)&&!share(t.gear))return "A chance must be 0 to 100.";
    for(const row of t.items){
      if(!share(row.chance))return itemName(row.item)+": the chance must be 0 to 100.";
      if(!whole(row.min??1,1,99)||!whole(row.max??1,1,99))return itemName(row.item)+": amounts must be 1 to 99.";
      if((row.min??1)>(row.max??1))return itemName(row.item)+": the least is more than the most.";
    }
    return "";
  }

  function buttons(){
    const dirty=drafts.has(current),wrong=current?problem():"";
    $("drSave").disabled=saving||!dirty||!!wrong;$("drUndo").disabled=saving||!dirty;
    $("drFeedback").textContent=saving?"Saving…":wrong||(dirty?"Unsaved changes":"Saved");$("drFeedback").classList.toggle("invalid",!!wrong);
    if(!current||wrong)return;
    const special=table().items.filter(row=>item(row.item).special);
    const none=special.reduce((all,row)=>all*(1-row.chance/100),1);
    $("drSummary").textContent=special.length?`At least one special ingredient in ${percent(100*(1-none))} of ${chest(current)?"chests":"kills"}`+(none<1?`, about every ${+(1/(1-none)).toFixed(1)}.`:"."):"No special ingredients.";
  }

  async function save(){
    const species=current;saving=true;buttons();
    try{
      data=await api("/api/monster-drops",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({revision:data.revision,species,table:table()})});
      drafts.delete(species);message("Drops of "+about(species).name+" saved.");
    }catch(error){message(error.message,true)}
    saving=false;list();if(species===current)sheet();
  }

  async function load(){
    try{
      [data,roster,spawns]=await Promise.all([api("/api/monster-drops"),api("/api/monster-gear"),api("/api/spawns")]);
      const groups=[["Special ingredients",i=>i.special],["Materials",i=>!i.special]].map(([title,test])=>{
        const group=node("optgroup");group.label=title;
        group.append(...data.items.filter(test).map(i=>new Option(itemName(i.key)+(i.special?"":" (T"+i.tier+")"),i.key)));return group;
      });
      const chosen=$("drItem").value;$("drItem").replaceChildren(...groups);if(chosen)$("drItem").value=chosen;
      const wanted=location.hash.split(":")[1];
      if(wanted&&data.tables[wanted])current=wanted;
      list();sheet();
    }catch(error){message(error.message,true)}
  }

  $("drSearch").oninput=()=>{if(data)list()};
  $("drBack").onclick=()=>{current="";if(location.hash!=="#drops")history.replaceState(null,"","#drops");list();sheet()};
  $("drGold").oninput=e=>change(t=>t.gold=e.target.value===""?null:e.target.valueAsNumber);
  $("drGear").oninput=e=>change(t=>t.gear=e.target.value===""?null:e.target.valueAsNumber);
  $("drAdd").onclick=()=>{change(t=>t.items.push({item:$("drItem").value,chance:5,min:1,max:1}));rows()};
  $("drUndo").onclick=()=>{drafts.delete(current);list();sheet()};
  $("drSave").onclick=save;
  const show=()=>{if(location.hash.split(":")[0]==="#drops")load()};
  window.addEventListener("hashchange",show);
  window.addEventListener("beforeunload",event=>{if(drafts.size)event.preventDefault()});
  show();
})();
