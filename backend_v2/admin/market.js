(() => {
  let chartRequest=0, chart, cursor=null;
  const plots=[["bmOffer","offer","#eeb35c"],["bmSupply","stock","#77c5d6"],
               ["bmDemand","demand","#96c984"],["bmPurse","purse","#e6d27a"],
               ["bmPaid","gold","#f5c27c"]];
  const number=n=>n>0 && n<0.0001?n.toExponential(2):n.toLocaleString(undefined,{maximumFractionDigits:6});
  const plain=n=>n.toLocaleString(undefined,{maximumFractionDigits:n<10?1:0});
  const stamp=t=>new Date(t).toLocaleString(undefined,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit"});

  function drawPlots() {
    if(!chart || $("bm").hidden)return;
    const {samples,payments,start,end,interval}=chart;
    for(const [id,key,color] of plots) {
      const canvas=$(id), width=canvas.clientWidth, height=canvas.clientHeight;
      if(width<100)continue;
      const scale=window.devicePixelRatio||1;
      canvas.width=width*scale;
      canvas.height=height*scale;
      const ctx=canvas.getContext("2d");
      ctx.scale(scale,scale);
      const bars=key==="gold";
      const from=bars?start:samples[0].at;
      const left=64, right=width-10, top=30, bottom=height-25;
      const duration=Math.max(1,end-from);
      const x=t=>left+(right-left)*(t-from)/duration;
      const max=bars?payments.reduce((n,p)=>Math.max(n,p.marketGold),1):
        samples.reduce((n,p)=>Math.max(n,p[key]),key==="demand"?0:1)||1;
      const y=v=>bottom-(bottom-top)*v/max;
      ctx.font="12px system-ui";
      ctx.textAlign="right";
      for(const value of [0,max/2,max]) {
        ctx.fillStyle="#c2b49f";
        ctx.fillText(plain(value),left-8,y(value)+4,54);
        ctx.fillStyle="#443224";
        ctx.fillRect(left,y(value),right-left,1);
      }
      ctx.fillStyle="#c2b49f";
      ctx.fillText("Now",right,height-4);
      ctx.textAlign="left";
      ctx.fillText(stamp(from),left,height-4);
      const at=cursor??end;
      let text;
      if(bars) {
        const w=Math.max(1,(right-left)/60-1);
        for(const p of payments) {
          ctx.fillStyle="#988abe";
          ctx.fillRect(x(p.at),y(p.marketGold),w,bottom-y(p.marketGold));
          ctx.fillStyle=color;
          ctx.fillRect(x(p.at)+w*0.2,y(p.gold),w*0.6,bottom-y(p.gold));
        }
        const time=start+Math.min(59,Math.floor((at-start)/interval))*interval;
        const p=payments.find(v=>v.at===time);
        text=stamp(time)+" · "+(p?.gold??0)+" selected / "+(p?.marketGold??0)+" total";
      } else {
        ctx.strokeStyle=color;
        ctx.lineWidth=2;
        ctx.beginPath();
        let current=samples[0];
        for(const p of samples) {
          ctx.lineTo(x(p.at),y(p[key]));
          if(p.at<=at)current=p;
        }
        ctx.stroke();
        ctx.fillStyle=color;
        ctx.beginPath();
        ctx.arc(x(current.at),y(current[key]),3,0,Math.PI*2);
        ctx.fill();
        text=at<from?"No earlier data":stamp(current.at)+" · "+plain(current[key]);
      }
      ctx.fillStyle=color;
      ctx.fillText(text,6,16,width-12);
      if(cursor!=null && cursor>=from) {
        ctx.fillStyle="#ffedd682";
        ctx.fillRect(x(at),top,1,bottom-top);
      }
    }
  }

  for(const [id] of plots) {
    $(id).onpointermove=e=>{
      if(!chart)return;
      const from=id==="bmPaid"?chart.start:chart.samples[0].at;
      const fraction=Math.max(0,Math.min(1,(e.offsetX-64)/Math.max(1,e.target.clientWidth-74)));
      cursor=from+(chart.end-from)*fraction;
      drawPlots();
    };
    $(id).onpointerleave=()=>{cursor=null;drawPlots();};
  }
  window.addEventListener("resize",drawPlots);

  async function trends() {
    const request=++chartRequest;
    if(!$("bmSeries").value)return;
    const [key,tier]=$("bmSeries").value.split(":");
    const params=new URLSearchParams({key,tier,hours:$("bmRange").value});
    try {
      const result=await api("/api/market/trends?"+params);
      if(request!==chartRequest)return;
      chart=result;
      const sum=k=>result.payments.reduce((n,p)=>n+p[k],0).toLocaleString();
      $("bmTotals").innerHTML=card("Market payout · gold",sum("marketGold"))+
        card("Selected payout · gold",sum("gold"))+card("Selected sales",sum("sales"));
      const minutes=result.interval/60000;
      const span=minutes>=60?number(minutes/60)+" hours":number(minutes)+(minutes===1?" minute":" minutes");
      $("bmPeriod").textContent="Item history begins "+stamp(result.samples[0].at)+
        ". Each bar covers "+span+" of the selected range. Hover for values.";
      drawPlots();
    } catch(error) {
      if(request===chartRequest)message(error.message,true);
    }
  }
  $("bmRange").onchange=$("bmSeries").onchange=()=>{cursor=null;trends();};
  function showTrends(prices) {
    const select=$("bmSeries");
    const options=prices.map(p=>new Option(name(p.type),p.type.key+":"+p.type.tier));
    const previous=select.value;
    if(options.length!==select.length || options.some((o,i)=>o.value!==select.options[i].value)) {
      select.replaceChildren(...options);
      if(options.some(o=>o.value===previous))select.value=previous;
      else if(prices.some(p=>p.stock>0))select.selectedIndex=prices.findIndex(p=>p.stock>0);
    }
    return trends();
  }

  const form=$("bmRule"), fields=["start","lowest","highest","daily_sales","daily_rise"];
  const percent=k=>k==="daily_rise"?100:1;
  const shown=(rule,k)=>Number((rule[k]*percent(k)).toPrecision(9));
  let settings=[], editing, saving=false;
  const chosen=()=>settings.find(p=>p.group===$("bmGroup").value && p.tier===Number($("bmTier").value));
  const read=k=>form.elements.namedItem(k).valueAsNumber;
  const dirty=()=>editing && fields.some(k=>read(k)!==shown(editing.rule,k));

  function preview() {
    const valid=form.checkValidity() && read("lowest")<=read("start") && read("start")<=read("highest");
    $("bmApply").disabled=saving || !valid || !dirty();
    if(!valid) {
      $("bmEstimate").textContent="Prices need lowest ≤ start ≤ highest.";
      return;
    }
    const daily=read("daily_sales"), rise=read("daily_rise");
    $("bmEstimate").textContent="With a full purse, gear that takes 100 gold of materials starts at "+
      number(read("start")*100)+" gold. While nobody sells it, it gains "+number(rise)+"% a day, up to "+
      number(read("highest")*100)+" gold. With 30 players, selling "+
      (daily<1?"one every "+number(Number((1/daily).toPrecision(3)))+" days":number(daily)+" a day")+
      " holds the price. More lowers it, down to "+number(read("lowest")*100)+" gold and less for a while after each sale.";
  }

  function edit(rule) {
    if(!rule)return;
    editing=rule;
    for(const k of fields)form.elements.namedItem(k).value=shown(rule.rule,k);
    $("bmFeedback").textContent="";
    preview();
  }

  function receiveRules(rows) {
    settings=rows;
    if(saving)return;
    if(!editing || !dirty()) {
      if(!editing || chosen().revision!==editing.revision)edit(chosen());
    } else if(chosen().revision!==editing.revision) {
      $("bmFeedback").textContent="Another admin changed this rule. Reload it to see the latest values.";
      $("bmApply").disabled=true;
    }
  }

  for(const picker of [$("bmGroup"),$("bmTier")])picker.onchange=()=>{
    if(dirty() && !confirm("Discard unsaved pricing changes?")) {
      $("bmGroup").value=editing.group;
      $("bmTier").value=editing.tier;
      return;
    }
    edit(chosen());
  };
  form.oninput=e=>{
    if(e.target.tagName==="INPUT") {
      $("bmFeedback").textContent="";
      preview();
    }
  };
  $("bmRevert").onclick=async()=>{
    await window.refreshMarket();
    edit(chosen());
  };
  form.onsubmit=async e=>{
    e.preventDefault();
    if(saving || !editing || $("bmApply").disabled)return;
    const payload={group:editing.group,tier:editing.tier,revision:editing.revision};
    for(const k of fields)payload[k]=read(k)/percent(k);
    saving=true;
    for(const control of form.elements)control.disabled=true;
    try {
      const result=await api("/api/market/pricing",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify(payload)});
      const rule={};
      for(const k of fields)rule[k]=payload[k];
      editing={...editing,rule,revision:payload.revision+1};
      $("bmFeedback").textContent=result.message;
      await window.refreshMarket();
    } catch(error) {
      $("bmFeedback").textContent=error.message;
    } finally {
      saving=false;
      for(const control of form.elements)control.disabled=false;
      preview();
    }
  };

  const tuning=$("bmTuning"), knob=k=>tuning.elements.namedItem(k);
  let purse, tuned, tuningBusy=false;
  const tuningDirty=()=>tuned && (knob("income").valueAsNumber!==tuned.income ||
    knob("demand").valueAsNumber!==tuned.demand || knob("gold").value!=="");
  function previewTuning() {
    const income=knob("income").valueAsNumber, demand=knob("demand").valueAsNumber;
    const full=purse ? purse.full/purse.income*income : 0;
    knob("gold").max=Math.floor(full*1.5);
    const valid=tuning.checkValidity();
    $("bmEndlessButton").textContent=purse.endless?"Back to a limited purse":"Make the purse endless…";
    $("bmEndlessButton").disabled=tuningBusy;
    $("bmEndless").classList.toggle("on",purse.endless);
    $("bmEndlessNote").textContent=purse.endless?
      "The purse is endless. Nothing limits how much gold the Black Market brings into the game.":
      "The Black Market always buys. With an endless purse, only the demand for each item lowers its price.";
    $("bmTune").disabled=tuningBusy || !valid || !tuningDirty() || purse.revision!==tuned.revision;
    if(!valid) {
      $("bmTuningNote").textContent="The gold in the purse must be a whole number from 0 to "+whole(knob("gold").max)+
        ". The other two must be above zero.";
      return;
    }
    const gold=knob("gold").value===""?purse.fill*full:knob("gold").valueAsNumber;
    $("bmTuningNote").textContent="The purse holds "+whole(gold)+" of "+whole(full)+" gold, "+
      (purse.endless?"which counts again once it is limited":"so all offers are at "+Math.round(100*Math.min(1.5,gold/full))+"%")+". At the current "+number(Number(purse.players.toFixed(1)))+
      " players it "+(purse.endless?"would earn ":"earns ")+whole(income*purse.players*24)+" gold a day. Prices can take "+
      number(Number((demand*Math.max(3,purse.players)/purse.usualPlayers).toPrecision(3)))+
      "% of the sales in the rules below.";
  }
  const whole=n=>Math.round(n).toLocaleString();
  function showTuning() {
    tuned={income:purse.income,demand:Number((purse.demand*100).toPrecision(9)),revision:purse.revision};
    knob("income").value=tuned.income;
    knob("demand").value=tuned.demand;
    knob("gold").value="";
    $("bmTuneFeedback").textContent="";
    previewTuning();
  }
  function receivePurse(row) {
    purse=row;
    if(tuningBusy)return;
    if(!tuned || (!tuningDirty() && tuned.revision!==purse.revision))showTuning();
    else {
      if(tuned.revision!==purse.revision)
        $("bmTuneFeedback").textContent="Another admin changed this. Reload to see the latest values.";
      previewTuning();
    }
  }
  tuning.oninput=()=>{$("bmTuneFeedback").textContent="";previewTuning();};
  $("bmTuneRevert").onclick=async()=>{await window.refreshMarket();showTuning();};
  tuning.onsubmit=e=>{
    e.preventDefault();
    if($("bmTune").disabled)return;
    const payload={income:knob("income").valueAsNumber,demand:knob("demand").valueAsNumber/100,
      endless:purse.endless,revision:tuned.revision};
    if(knob("gold").value!=="")payload.gold=knob("gold").valueAsNumber;
    return saveTuning(payload);
  };
  $("bmEndlessButton").onclick=()=>{
    if(tuningBusy || !purse)return;
    const question=purse.endless?
      "Limit the purse again? It holds "+whole(purse.gold)+" gold, so all offers go to "+Math.round(purse.fill*100)+"% at once.":
      "Make the purse endless?\n\nThe Black Market then creates as much gold as players can sell for. "+
      "In a simulation that was about twice as much as with the usual purse, and three times with only two players. "+
      "Gold decides who wins, and what was paid out cannot be taken back.\n\n"+
      "Prices of items that are sold a lot still fall. You can limit the purse again at any time.";
    // Unsaved changes in the fields stay unsaved.
    if(confirm(question))saveTuning({income:purse.income,demand:purse.demand,endless:!purse.endless,revision:purse.revision});
  };
  async function saveTuning(payload) {
    tuningBusy=true;
    for(const control of tuning.elements)control.disabled=true;
    let text;
    try {
      text=(await api("/api/market/tuning",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify(payload)})).message;
      await window.refreshMarket();
      showTuning();
    } catch(error) {
      text=error.message;
    } finally {
      tuningBusy=false;
      for(const control of tuning.elements)control.disabled=false;
      previewTuning();
      $("bmTuneFeedback").textContent=text;
    }
  }

  let offset=0, selected="", pageRequest=0, historyRequest=0, debounce;
  const name=row=>label(row.key)+" · T"+row.tier;
  const time=ms=>new Date(ms).toLocaleString();
  const reasons={craft:"Crafted",auction:"Auction transfer",black_market_sale:"Sold to Black Market",
    boss_loot:"Boss drop",chest_opened:"Placed in a chest",chest_loot:"Taken from a chest",chest_expired:"Destroyed with a chest",death:"Destroyed by death",expire_drops:"Drop expired",smith_sale:"Sold to blacksmith",trader_sale:"Sold to trader"};

  async function inspect(id) {
    const request=++historyRequest;
    const detail=$("bmDetail");
    if(selected!==id) detail.textContent="Loading history…";
    selected=id;
    for(const button of $("bmItems").querySelectorAll("button"))
      button.setAttribute("aria-pressed",button.dataset.id===id);
    try {
      const row=await api("/api/market/history?id="+encodeURIComponent(id));
      if(request!==historyRequest)return;
      const owner=row.pooled?"Black Market":row.owner==null?"No current owner":
        row.events.at(-1).username+" (#"+row.owner+")";
      const html='<strong>'+esc(name(row))+'</strong><small>'+esc(row.uuid)+'</small>'+
        '<p>Crafted by '+esc(row.maker)+' · Current owner: '+esc(owner)+'</p><ol>'+
        row.events.map(e=>'<li>'+esc(reasons[e.reason]||label(e.reason))+
          (e.character==null?"":" · "+esc(e.username)+" (#"+e.character+")")+
          '<small>'+esc(time(e.time))+'</small></li>').join("")+'</ol>';
      if(detail.dataset.last!==html || !detail.querySelector("ol")) {
        detail.innerHTML=html;
        detail.dataset.last=html;
      }
    } catch(error) {
      if(request!==historyRequest)return;
      detail.textContent=error.message;
      selected="";
    }
  }

  window.refreshMarket=async function() {
    const request=++pageRequest;
    const params=new URLSearchParams({scope:$("bmScope").value,search:$("bmFilter").value,offset});
    try {
      const data=await api("/api/market?"+params);
      if(request!==pageRequest)return;
      receiveRules(data.settings);
      receivePurse(data.purse);
      const stock=data.prices.filter(p=>p.stock>0);
      const p=data.purse;
      $("bmCards").innerHTML=card("Gold in the purse",p.endless?"Endless":whole(p.gold)+" / "+whole(p.full))+
        card("All offers at",(p.endless?100:Math.round(p.fill*100))+"%")+
        card("Players, by what they gather",number(Number(p.players.toFixed(1))))+
        card("Paid out in 24 hours · gold",whole(p.paidDay))+card("Items in pool",stock.reduce((n,p)=>n+p.stock,0))+
        card("Stocked types",stock.length+" / "+data.prices.length)+card("Gold paid for current stock",data.paid);
      const body=$("bmItems");
      const html=data.items.map(row=>'<tr><td><button data-id="'+esc(row.uuid)+'" aria-pressed="'+
        (row.uuid===selected)+'">'+esc(name(row))+'<small>'+esc(row.uuid.slice(0,8))+'</small></button></td><td>'+
        esc(row.maker)+'</td><td>'+(row.paid??"—")+'</td><td>'+(row.pooled?"Sold":"Boss drop")+
        '<small>'+esc(time(row.changed))+'</small></td></tr>').join("") ||
        '<tr><td colspan="4">'+(params.get("search")||offset?"No matching items.":"No equipment here yet.")+'</td></tr>';
      if(body.innerHTML!==html)body.innerHTML=html;
      $("bmPage").textContent=data.items.length?(offset+1)+"–"+(offset+data.items.length):"0 items";
      $("bmPrev").disabled=!offset;
      $("bmNext").disabled=!data.more;
      $("bmPrices").innerHTML=data.prices.map(p=>'<tr><td>'+esc(name(p.type))+'</td><td>'+
        esc(label(p.type.group))+'</td><td>'+whole(p.offer)+'</td><td>'+whole(p.cost)+
        '</td><td><meter min="0" max="200" value="'+Math.min(200,p.demand)+'"></meter>'+Math.round(p.demand)+
        '%</td><td>'+p.stock+'</td><td>'+number(Number(p.dailySales.toPrecision(2)))+'</td></tr>').join("");
      await Promise.all([showTrends(data.prices),selected ? inspect(selected) : null]);
    } catch(error) {
      if(request===pageRequest)message(error.message,true);
    }
  };
  $("bmItems").onclick=e=>{
    const button=e.target.closest("button");
    if(button) {
      $("bmId").value=button.dataset.id;
      inspect(button.dataset.id);
    }
  };
  $("bmLookup").onsubmit=e=>{e.preventDefault();inspect($("bmId").value.trim());};
  $("bmFilter").oninput=()=>{
    clearTimeout(debounce);
    offset=0;
    debounce=setTimeout(window.refreshMarket,200);
  };
  $("bmScope").onchange=()=>{offset=0;window.refreshMarket();};
  $("bmNext").onclick=()=>{offset+=50;window.refreshMarket();};
  $("bmPrev").onclick=()=>{offset=Math.max(0,offset-50);window.refreshMarket();};
  window.addEventListener("hashchange",()=>{if(location.hash==="#market")window.refreshMarket();});
})();
