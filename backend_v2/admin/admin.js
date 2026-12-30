const $=id=>document.getElementById(id);let selectedCharacter=null,items=[],itemIndex=new Map(),timer=null;
async function api(path,options={}){const r=await fetch(path,{cache:"no-store",...options});const t=await r.text();let data={};try{data=t?JSON.parse(t):{}}catch{throw Error(t||`HTTP ${r.status}`)}if(!r.ok||data.error)throw Error(data.error||`HTTP ${r.status}`);return data}
function message(text,error=false){const e=$("message");e.textContent=text;e.className="show"+(error?" error":"");clearTimeout(message.timer);message.timer=setTimeout(()=>e.className="",5000)}
function card(k,v){return `<div class="card"><b>${esc(label(k))}</b><span>${esc(v??"—")}</span></div>`}
function esc(s){return String(s??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;")}
function label(s){return String(s??"").replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase())}
// The names players see. The map ids are older.
const mapTitles={town:"Greenmarch",wetlands:"The Hollow Mire",island:"Flying Islands",graveyard:"Palegrave",
  desert:"Ashkari Bazaar",ruins2:"Tollhaven",pines:"Riverpine",sobioor:"Sobioor",dragon_lair:"Black Dragon Lair",cave2:"The Lantern Deep"};
function mapName(id){return mapTitles[id]??label(id)}
function pos(r){return r&&r.x!=null?`${Number(r.x).toFixed(2)} / ${Number(r.z).toFixed(2)} / ${Number(r.height).toFixed(2)}`:"—"}
function addRow(body,values,click){const tr=document.createElement("tr");for(const v of values){const td=document.createElement("td");td.append(v??"");tr.appendChild(td)}if(click)tr.addEventListener("click",click);body.appendChild(tr)}
async function refresh(){try{const [status,metrics,players,chars]=await Promise.all([api("/api/status"),api("/api/metrics"),api("/api/players"),api("/api/accounts")]);renderStatus(status);renderMetrics(metrics);renderPlayers(players);window.renderRoster?.(chars);await renderLogs();if(location.hash==="#network")await refreshNetwork();if(location.hash==="#market")await window.refreshMarket();$("updated").textContent=`Updated ${new Date().toLocaleTimeString()}`}catch(e){message(e.message,true)}}
function renderStatus(s){$("config").innerHTML=["websocket_port","dashboard","database","event_metrics"].map(k=>card(k,s.summary[k])).join("");$("status").innerHTML=Object.entries(s.summary||{}).map(([k,v])=>card(k,v)).join("");$("regions").innerHTML=(s.regions||[]).map(r=>`<span class="chip">${esc(label(r.region))} · ${r.players} players · ${r.bots} bots · ${r.monsters} monsters</span>`).join("")}
function renderMetrics(m){const buckets=m.buckets||[];const count=buckets.reduce((n,b)=>n+Number(b.count||0),0),errors=buckets.reduce((n,b)=>n+Number(b.error_count||0),0);$("metricSummary").innerHTML=[card("Events",count),card("Errors",errors),card("Queue depth",m.queue_depth),card("Dropped samples",m.dropped_samples),card("Metrics worker",m.consumer_running?"running":"stopped"),card("Processed",m.processed_samples)].join("");const totals=new Map();for(const b of buckets)for(const [name,v] of Object.entries(b.event_types||{})){const x=totals.get(name)||{count:0,total:0,max:0,errors:0};x.count+=Number(v.count||0);x.total+=Number(v.total_duration_ms||0);x.max=Math.max(x.max,Number(v.max_duration_ms||0));x.errors+=Number(v.error_count||0);totals.set(name,x)}$("eventRows").replaceChildren();for(const [n,v] of [...totals].sort((a,b)=>b[1].count-a[1].count))addRow($("eventRows"),[n,v.count,(v.total/v.count||0).toFixed(3),v.max.toFixed(3),v.errors]);drawChart(buckets)}
function drawChart(b){const c=$("events"),w=c.clientWidth||800,h=170,d=devicePixelRatio||1;c.width=w*d;c.height=h*d;const x=c.getContext("2d");x.scale(d,d);x.clearRect(0,0,w,h);const vals=b.slice(-120).map(v=>Number(v.count||0)),max=Math.max(1,...vals);x.strokeStyle="#d5a65f";x.lineWidth=2;x.beginPath();vals.forEach((v,i)=>{const px=18+(w-36)*(vals.length<2?1:i/(vals.length-1)),py=h-25-(h-45)*v/max;i?x.lineTo(px,py):x.moveTo(px,py)});x.stroke();x.fillStyle="#bcad99";x.fillText(`events per second · peak ${max}`,18,16)}
function renderPlayers(rows){const b=$("players");b.replaceChildren();if(!rows.length)addRow(b,["No online players","","","","","","","","",""]);for(const p of rows)addRow(b,[`${p.name} (#${p.character_id})`,`${p.username} (#${p.account_id})`,label(p.region),`${Number(p.x).toFixed(2)} / ${Number(p.z).toFixed(2)} / ${Number(p.height).toFixed(2)}`,p.gold,`${p.hp} / ${p.max_hp}`,`${p.moving?"moving":"idle"} · ${p.movement_owner}`,p.sample_age_ms>2500?"stale":p.rtt_ms??"—",p.jitter_ms??"—",p.ws_buffered==null?"—":p.ws_buffered?"pending":"clear"],()=>window.openPlayer(p.character_id))}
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
async function refreshNetwork(){try{const [overview]=await Promise.all([api("/api/network"),window.refreshNetworkCharts?.()]);renderNetwork(overview)}catch(e){message(e.message,true)}}
async function loadItems(){items=await api("/api/items");itemIndex.clear();const edit=$("editTier");edit.replaceChildren();for(const i of items){itemIndex.set(`${i.key}:${i.tier}`,i);if(i.editable){const o=document.createElement("option");o.value=`${i.key}:${i.tier}`;o.textContent=`${i.name} (${i.key}) · T${i.tier}`;edit.appendChild(o)}}edit.addEventListener("change",editSelection);$("saveItem").addEventListener("click",saveItem);editSelection()}
function editSelection(){const [key,tier]= $("editTier").value.split(":");const i=itemIndex.get(`${key}:${tier}`);if(!i)return;$("editName").value=i.name;const s=$("statEditor");s.replaceChildren();for(const [k,v] of Object.entries(i.stats||{})){const l=document.createElement("label");l.textContent=label(k);const input=document.createElement("input");input.type="number";input.step="1";input.value=v;input.dataset.stat=k;l.appendChild(input);s.appendChild(l)}}
let itemRules={};const RULES=["no_destroy","no_trade","no_sell","contraband"];
function ruleName(key){const own=items.filter(i=>i.key===key);return own.length===1&&own[0].slot!=="material"?own[0].name:label(key)}
async function loadRules(){itemRules=await api("/api/item-rules");renderRules()}
function renderRules(){const body=$("ruleRows"),add=$("ruleAdd");body.replaceChildren();const listed=Object.keys(itemRules).filter(k=>itemRules[k].shown||RULES.some(r=>itemRules[k][r]));for(const key of listed)addRow(body,[ruleName(key),...RULES.map(rule=>{const box=document.createElement("input");box.type="checkbox";box.checked=!!itemRules[key][rule];box.setAttribute("aria-label",`${ruleName(key)}: ${rule}`);box.addEventListener("change",()=>saveRule(key,rule,box));return box})]);const keys=[...new Set(items.map(i=>i.key))].filter(k=>!listed.includes(k)).sort((a,b)=>ruleName(a).localeCompare(ruleName(b)));add.replaceChildren(new Option("Choose an item…",""),...keys.map(k=>new Option(ruleName(k),k)))}
async function saveRule(key,rule,box){const next={...itemRules[key],[rule]:box.checked};box.disabled=true;try{const body={key};for(const r of RULES)body[r]=!!next[r];const r=await api("/api/item-rules",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});itemRules[key]={...next,shown:true};message(`${ruleName(key)}: ${r.message}`)}catch(e){box.checked=!box.checked;message(e.message,true)}box.disabled=false}
$("ruleAdd").addEventListener("change",e=>{const key=e.target.value;if(key){itemRules[key]={...itemRules[key],shown:true};renderRules()}});
async function saveItem(){try{const [key,tier]=$("editTier").value.split(":");const stats={};for(const e of $("statEditor").querySelectorAll("input"))stats[e.dataset.stat]=Number(e.value);const r=await api("/api/edit-item",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({key,tier:Number(tier),name:$("editName").value,stats})});message(r.message);await loadItems()}catch(e){message(e.message,true)}}
async function bind(form,path,fields){$(form).addEventListener("submit",async e=>{e.preventDefault();try{const body={};for(const f of fields)body[f]=e.currentTarget.elements[f].value;const r=await api(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});message(r.message);await refresh()}catch(x){message(x.message,true)}})}
$("refresh").addEventListener("click",refresh);$("auto").addEventListener("change",()=>{clearInterval(timer);if($("auto").checked)timer=setInterval(refresh,3000)});bind("createAccount","/api/create-account",["username","password","characterName"]);loadItems().then(loadRules).then(refresh).catch(e=>message(e.message,true));timer=setInterval(refresh,3000);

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
  const page=buttons.find(b=>b.dataset.view===location.hash.slice(1).split(":")[0])?.dataset.view||"overview";
  for(const button of buttons) button.setAttribute("aria-pressed",button.dataset.view===page);
  for(const section of document.querySelectorAll("[data-page]")){
    section.hidden=section.dataset.page!==page;
    if(section.tagName==="DETAILS") section.open=!section.hidden;
  }
  if(page==="network")refreshNetwork();
  if(page==="resources")window.refreshResources?.();
  if(page==="music")window.refreshMusic?.();
}
for(const button of $("tabs").children) button.onclick=()=>location.hash=button.dataset.view;
window.addEventListener("hashchange",switchPage);
switchPage();
setInterval(()=>{if($("auto").checked&&location.hash==="#network")refreshNetwork()},1000);
const networkPanel=document.querySelector('[data-page="network"]');
if(networkPanel)networkPanel.addEventListener("click",event=>{const button=event.target.closest("button[data-net-key]");if(button)sortNetworkBy(button)});
