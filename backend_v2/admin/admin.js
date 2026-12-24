const $=id=>document.getElementById(id);let selectedCharacter=null,items=[],itemIndex=new Map(),timer=null;
async function api(path,options={}){const r=await fetch(path,{cache:"no-store",...options});const t=await r.text();let data={};try{data=t?JSON.parse(t):{}}catch{throw Error(t||`HTTP ${r.status}`)}if(!r.ok||data.error)throw Error(data.error||`HTTP ${r.status}`);return data}
function message(text,error=false){const e=$("message");e.textContent=text;e.className="show"+(error?" error":"");clearTimeout(message.timer);message.timer=setTimeout(()=>e.className="",5000)}
function card(k,v){return `<div class="card"><b>${esc(label(k))}</b><span>${esc(v??"—")}</span></div>`}
function esc(s){return String(s??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;")}
function label(s){return String(s??"").replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase())}
function pos(r){return r&&r.x!=null?`${Number(r.x).toFixed(2)} / ${Number(r.z).toFixed(2)} / ${Number(r.height).toFixed(2)}`:"—"}
function addRow(body,values,click){const tr=document.createElement("tr");for(const v of values){const td=document.createElement("td");td.textContent=v??"";tr.appendChild(td)}if(click)tr.addEventListener("click",click);body.appendChild(tr)}
async function refresh(){try{const [status,metrics,players,chars,mobs]=await Promise.all([api("/api/status"),api("/api/metrics"),api("/api/players"),api("/api/accounts"),api("/api/monsters")]);renderStatus(status);renderMetrics(metrics);renderPlayers(players);renderCharacters(chars);renderMonsters(mobs);await renderLogs();if(location.hash==="#network")await refreshNetwork();if(location.hash==="#market")await window.refreshMarket();if(selectedCharacter)await selectCharacter(selectedCharacter,false);$("updated").textContent=`Updated ${new Date().toLocaleTimeString()}`}catch(e){message(e.message,true)}}
function renderStatus(s){$("config").innerHTML=["websocket_port","dashboard","database","event_metrics"].map(k=>card(k,s.summary[k])).join("");$("status").innerHTML=Object.entries(s.summary||{}).map(([k,v])=>card(k,v)).join("");$("regions").innerHTML=(s.regions||[]).map(r=>`<span class="chip">${esc(label(r.region))} · ${r.players} players · ${r.monsters} monsters</span>`).join("")}
function renderMetrics(m){const buckets=m.buckets||[];const count=buckets.reduce((n,b)=>n+Number(b.count||0),0),errors=buckets.reduce((n,b)=>n+Number(b.error_count||0),0);$("metricSummary").innerHTML=[card("Events",count),card("Errors",errors),card("Queue depth",m.queue_depth),card("Dropped samples",m.dropped_samples),card("Metrics worker",m.consumer_running?"running":"stopped"),card("Processed",m.processed_samples)].join("");const totals=new Map();for(const b of buckets)for(const [name,v] of Object.entries(b.event_types||{})){const x=totals.get(name)||{count:0,total:0,max:0,errors:0};x.count+=Number(v.count||0);x.total+=Number(v.total_duration_ms||0);x.max=Math.max(x.max,Number(v.max_duration_ms||0));x.errors+=Number(v.error_count||0);totals.set(name,x)}$("eventRows").replaceChildren();for(const [n,v] of [...totals].sort((a,b)=>b[1].count-a[1].count))addRow($("eventRows"),[n,v.count,(v.total/v.count||0).toFixed(3),v.max.toFixed(3),v.errors]);drawChart(buckets)}
function drawChart(b){const c=$("events"),w=c.clientWidth||800,h=170,d=devicePixelRatio||1;c.width=w*d;c.height=h*d;const x=c.getContext("2d");x.scale(d,d);x.clearRect(0,0,w,h);const vals=b.slice(-120).map(v=>Number(v.count||0)),max=Math.max(1,...vals);x.strokeStyle="#d5a65f";x.lineWidth=2;x.beginPath();vals.forEach((v,i)=>{const px=18+(w-36)*(vals.length<2?1:i/(vals.length-1)),py=h-25-(h-45)*v/max;i?x.lineTo(px,py):x.moveTo(px,py)});x.stroke();x.fillStyle="#bcad99";x.fillText(`events per second · peak ${max}`,18,16)}
function renderPlayers(rows){const b=$("players");b.replaceChildren();if(!rows.length)addRow(b,["No online players","","","","","","","","",""]);for(const p of rows)addRow(b,[`${p.name} (#${p.character_id})`,`${p.username} (#${p.account_id})`,label(p.region),`${Number(p.x).toFixed(2)} / ${Number(p.z).toFixed(2)} / ${Number(p.height).toFixed(2)}`,p.gold,`${p.hp} / ${p.max_hp}`,`${p.moving?"moving":"idle"} · ${p.movement_owner}`,p.sample_age_ms>2500?"stale":p.rtt_ms??"—",p.jitter_ms??"—",p.ws_buffered==null?"—":p.ws_buffered?"pending":"clear"],()=>selectCharacter(p.character_id))}
function renderCharacters(rows){const b=$("characters");b.replaceChildren();for(const p of rows)addRow(b,[p.character_id,p.username,p.name,label(p.region),pos(p),p.gold,p.bank_gold,p.online?"online":"offline"],()=>selectCharacter(p.character_id))}
function renderMonsters(rows){const b=$("monsters");b.replaceChildren();for(const m of rows)addRow(b,[label(m.region),m.species,`${Number(m.x).toFixed(1)} / ${Number(m.z).toFixed(1)} / ${Number(m.height).toFixed(1)}`,m.target||"—"]);if(!rows.length)addRow(b,["No monsters","","",""])}
async function selectCharacter(id,updateHint=true){selectedCharacter=id;const d=await api(`/api/character?id=${encodeURIComponent(id)}`);if(!d.character)return;const c=d.character;$("selectionHint").textContent=`${c.name} · account ${c.username} (#${c.account_id}) · ${c.online?"online":"offline"}`;$("characterSummary").innerHTML=[card("Character",`${c.name} (#${c.character_id})`),card("Region",label(c.region)),card("Position",pos(c.position)),card("Gold",c.gold),card("Bank gold",c.bank_gold),card("Health",c.hp==null?"offline":`${c.hp} / ${c.max_hp}`),card("Equipment score",`${(c.equipment||[]).length} equipped`)].join("");for(const f of ["giveItem","giveGold"]){const i=$(f).elements.characterId;i.value=id}const eq=$("equipment");eq.innerHTML=(c.equipment||[]).map(i=>`<span class="chip">${esc(label(i.slot))}: ${esc(label(i.name||i.key))} · T${i.tier}</span>`).join("")||`<span class="chip">No equipped items</span>`;$("stats").innerHTML=Object.entries(c.stats||{}).map(([k,v])=>card(k,v)).join("");const inv=$("inventory");inv.replaceChildren();for(const [slot,i] of Object.entries(c.slots||{}))addRow(inv,[/^\d+$/.test(slot)?"Bag":"Equipped",slot,label(i.key),i.tier,i.count]);for(const [slot,i] of Object.entries(c.vault||{}))addRow(inv,["Bank",slot,label(i.key),i.tier,i.count]);if(!inv.children.length)addRow(inv,["No saved inventory","","","",""]);const q=$("quests");q.innerHTML=(Array.isArray(c.quests)?c.quests:[]).map(v=>`<span class="chip">${esc(label(v.questId))} · ${esc(v.state)}</span>`).join("")||`<span class="chip">No quest records</span>`}
async function renderLogs(){const q=selectedCharacter?`?characterId=${selectedCharacter}`:"";const [gold,actions]=await Promise.all([api(`/api/gold-ledger${q}`),api(`/api/action-log${q}`)]);renderLog("ledger",gold,r=>`#${r.id} · ${r.character_id} · ${r.currency} ${r.delta>0?"+":""}${r.delta} → ${r.balance_after} · ${label(r.reason)} · ${new Date(r.created_at).toLocaleString()}`);renderLog("actions",actions,r=>`#${r.id} · ${r.character_id} · ${label(r.action)} · ${r.details} · ${new Date(r.created_at).toLocaleString()}`)}
function renderLog(id,rows,fn){$(id).innerHTML=rows.length?rows.map(r=>`<div>${esc(fn(r))}</div>`).join(""):`<div>No recorded activity yet</div>`}
function netHex(code){return "0x"+Number(code||0).toString(16).toUpperCase().padStart(4,"0")}
function netStamp(ms){const n=Number(ms);if(!Number.isFinite(n)||n<=0)return "—";const d=new Date(n);return d.toLocaleTimeString()+"."+String(d.getMilliseconds()).padStart(3,"0")}
function netBytes(n){n=Number(n||0);if(n<1024)return n+" B";if(n<1048576)return (n/1024).toFixed(1)+" KB";return (n/1048576).toFixed(1)+" MB"}
const networkSort={incoming:{key:"count",dir:-1},outgoing:{key:"count",dir:-1}};
let networkData=null;
function netSortValue(row,key){if(key==="message")return String(row.message??"");return Number(row[key]??0)||0}
function netSortRows(rows,state){const dir=state.dir;return rows.slice().sort((a,b)=>{const x=netSortValue(a,state.key),y=netSortValue(b,state.key);const order=typeof x==="string"?x.localeCompare(y,undefined,{sensitivity:"base"}):x-y;if(order)return order*dir;return Number(a.code||0)-Number(b.code||0)})}
function updateNetworkSortHeaders(){for(const side of ["incoming","outgoing"]){const state=networkSort[side];for(const button of document.querySelectorAll(`button[data-net-side="${side}"]`)){const th=button.closest("th"),active=button.dataset.netKey===state.key;th.setAttribute("aria-sort",active?(state.dir>0?"ascending":"descending"):"none");const arrow=button.querySelector(".netArrow");if(arrow)arrow.textContent=active?(state.dir>0?"▲":"▼"):"↕"}}}
function sortNetworkBy(button){const side=button.dataset.netSide,state=networkSort[side];if(!state)return;const key=button.dataset.netKey;if(state.key===key)state.dir=-state.dir;else{state.key=key;state.dir=key==="message"?1:-1}if(networkData)renderNetwork(networkData);else updateNetworkSortHeaders()}
function renderNetworkSide(side,bodyId,summaryId,data){const rows=data&&Array.isArray(data.messages)?data.messages:[];$(summaryId).textContent=`${Number((data&&data.total_count)||0).toLocaleString()} messages · ${netBytes((data&&data.total_bytes)||0)}`;$(bodyId).innerHTML=rows.length?netSortRows(rows,networkSort[side]).map(m=>`<tr><td><span class="netName">${esc(m.message)}</span><small class="netCode">${netHex(m.code)}</small></td><td>${Number(m.count).toLocaleString()}</td><td>${Number(m.bytes).toLocaleString()} B</td><td>${Number(m.avg_bytes).toFixed(1)} B</td><td>${esc(netStamp(m.last_ms))}</td></tr>`).join(""):`<tr><td colspan="5">No messages captured yet</td></tr>`}
function renderNetwork(d){networkData=d;renderNetworkSide("incoming","networkIncoming","networkInSummary",d&&d.incoming);renderNetworkSide("outgoing","networkOutgoing","networkOutSummary",d&&d.outgoing);const rows=d&&Array.isArray(d.log)?d.log:[];$("networkLog").innerHTML=rows.length?rows.map(r=>`<tr><td>${esc(netStamp(r.at_ms))}</td><td><span class="netDir ${esc(r.direction)}">${r.direction==="in"?"IN":"OUT"}</span></td><td><span class="netName">${esc(r.message)}</span><small class="netCode">${netHex(r.code)}</small></td><td>conn ${Number(r.conn)} · seq ${Number(r.sequence)} · ${Number(r.bytes).toLocaleString()} B</td></tr>`).join(""):`<tr><td colspan="4">No messages captured yet</td></tr>`;$("networkLogMeta").textContent=rows.length?`${rows.length} latest · newest first`:"";updateNetworkSortHeaders()}
async function refreshNetwork(){try{renderNetwork(await api("/api/network"))}catch(e){message(e.message,true)}}
async function loadItems(){items=await api("/api/items");itemIndex.clear();const edit=$("editTier"),grant=$("grantKey");edit.replaceChildren();grant.replaceChildren();const grantKeys=new Set();for(const i of items){itemIndex.set(`${i.key}:${i.tier}`,i);if(i.editable){const o=document.createElement("option");o.value=`${i.key}:${i.tier}`;o.textContent=`${i.name} (${i.key}) · T${i.tier}`;edit.appendChild(o)}if(!grantKeys.has(i.key)){grantKeys.add(i.key);const g=document.createElement("option");g.value=i.key;g.textContent=`${i.name} (${i.key})`;grant.appendChild(g)}}$("grantTier").replaceChildren();for(let i=1;i<=6;i++){const o=document.createElement("option");o.value=i;o.textContent=`Tier ${i}`;$("grantTier").appendChild(o)}edit.addEventListener("change",editSelection);$("saveItem").addEventListener("click",saveItem);editSelection()}
function editSelection(){const [key,tier]= $("editTier").value.split(":");const i=itemIndex.get(`${key}:${tier}`);if(!i)return;$("editName").value=i.name;const s=$("statEditor");s.replaceChildren();for(const [k,v] of Object.entries(i.stats||{})){const l=document.createElement("label");l.textContent=label(k);const input=document.createElement("input");input.type="number";input.step="1";input.value=v;input.dataset.stat=k;l.appendChild(input);s.appendChild(l)}}
async function saveItem(){try{const [key,tier]=$("editTier").value.split(":");const stats={};for(const e of $("statEditor").querySelectorAll("input"))stats[e.dataset.stat]=Number(e.value);const r=await api("/api/edit-item",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({key,tier:Number(tier),name:$("editName").value,stats})});message(r.message);await loadItems()}catch(e){message(e.message,true)}}
async function bind(form,path,fields){$(form).addEventListener("submit",async e=>{e.preventDefault();try{const body={};for(const f of fields)body[f]=e.currentTarget.elements[f].value;const r=await api(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});message(r.message);await refresh()}catch(x){message(x.message,true)}})}
$("refresh").addEventListener("click",refresh);$("auto").addEventListener("change",()=>{clearInterval(timer);if($("auto").checked)timer=setInterval(refresh,3000)});bind("giveItem","/api/give-item",["characterId","key","tier","count"]);bind("giveGold","/api/give-gold",["characterId","amount"]);bind("createAccount","/api/create-account",["username","password","characterName"]);loadItems().then(refresh).catch(e=>message(e.message,true));timer=setInterval(refresh,3000);

let chatCursor=0, chatRequest=0;
async function reviewChat(before=0) {
  const request=++chatRequest;
  const query=new URLSearchParams({before,channel:$("chatChannel").value,user:$("chatUser").value.trim().replace(/^@/,"")});
  try {
    const rows=await api("/api/chat?"+query);
    if(request!==chatRequest)return;
    const body=$("chatRows");
    body.replaceChildren();
    for(const row of rows.slice(0,100)) {
      addRow(body,[new Date(row.sentMs).toLocaleString(),row.region,row.channel,
        row.sender+" (#"+row.character+")",row.recipient||"—",row.message]);
    }
    if(!rows.length)addRow(body,["No messages","","","","",""]);
    chatCursor=rows.length>100?rows[99].id:0;
    $("chatOlder").disabled=!chatCursor;
  } catch(error) { message(error.message,true); }
}
$("chatPanel").ontoggle=()=>{if($("chatPanel").open)reviewChat()};
$("chatLatest").onclick=()=>reviewChat();
$("chatOlder").onclick=()=>reviewChat(chatCursor);
$("chatChannel").onchange=()=>reviewChat();
$("chatUser").onkeydown=e=>{if(e.key==="Enter")reviewChat()};

function switchPage(){
  const buttons=[...$("tabs").children];
  const page=buttons.find(b=>b.dataset.view===location.hash.slice(1))?.dataset.view||"overview";
  for(const button of buttons) button.setAttribute("aria-pressed",button.dataset.view===page);
  for(const section of document.querySelectorAll("[data-page]")){
    section.hidden=section.dataset.page!==page;
    if(section.tagName==="DETAILS") section.open=!section.hidden;
  }
  if(page==="network")refreshNetwork();
}
for(const button of $("tabs").children) button.onclick=()=>location.hash=button.dataset.view;
window.addEventListener("hashchange",switchPage);
switchPage();
setInterval(()=>{if($("auto").checked&&location.hash==="#network")refreshNetwork()},1000);
const networkPanel=document.querySelector('[data-page="network"]');
if(networkPanel)networkPanel.addEventListener("click",event=>{const button=event.target.closest("button[data-net-key]");if(button)sortNetworkBy(button)});
