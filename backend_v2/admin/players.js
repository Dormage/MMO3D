"use strict";
/* Players page: every character, with the inventory window of the game. */
(() => {
  const slotNames = {main_hand: "Main hand", off_hand: "Off hand", helmet: "Head", chest: "Body", legs: "Legs",
    boots: "Feet", back: "Back", neck: "Neck", ring: "Ring I", ring2: "Ring II"};
  const sides = {invLeft: ["helmet", "chest", "legs", "boots"],
    invRight: ["neck", "back", "ring", "ring2", "off_hand"], invMain: ["main_hand"]};
  const BAG = 35, BANK = 45;
  /* Picture and own tier of everything that stacks, as in item_catalog.gd. */
  const materials = {
    wood_log: ["logs", 1], ore: ["ore", 1], knowledge_essence: ["essence", 1],
    scavenged_wood: ["wood_t1", 1], seasoned_wood: ["wood_t2", 2], treated_wood: ["wood_t3", 3],
    densified_wood: ["wood_t4", 4], tempered_wood: ["wood_t5", 5], primordial_wood: ["wood_t6", 6],
    slag_metal: ["metal_t1", 1], smelted_metal: ["metal_t2", 2], purified_metal: ["metal_t3", 3],
    annealed_metal: ["metal_t4", 4], tempered_metal: ["metal_t5", 5], primordial_metal: ["metal_t6", 6],
    knowledge_dust: ["knowledge_t1", 1], knowledge_fragment: ["knowledge_t2", 2], knowledge_shard: ["knowledge_t3", 3],
    knowledge_core: ["knowledge_t4", 4], ancient_knowledge: ["knowledge_t5", 5], primordial_knowledge: ["knowledge_t6", 6],
    primordial_shard: ["primordial_shard", 6], prism_shard: ["delver_crystal", 4], azure_scale: ["azure_scale", 5],
    solar_thread: ["whisper_thread", 6], straight_guard: ["straight_guard", 1], razor_fang: ["razor_fang", 1],
    longblade_spine: ["longblade_spine", 1], venom_extractor: ["venom_extractor", 1],
    /* Special ingredients. They come in tiers 1 to 5. */
    crescent_fang: ["crescent_fang", 1], weighted_chain_link: ["weighted_chain_link", 1], stone_knuckle: ["stone_knuckle", 1],
    cleaver_horn: ["cleaver_horn", 1], triple_barb: ["triple_barb", 1], reaper_talon: ["reaper_talon", 1],
    piercing_horn: ["piercing_horn", 1], flexible_antler: ["flexible_antler", 1], giant_sinew: ["giant_sinew", 1],
    serpent_rod: ["serpent_rod", 1], looped_focus: ["looped_focus", 1], prismatic_eye: ["prismatic_eye", 1],
    bulwark_rim: ["bulwark_rim", 1], whisper_thread: ["whisper_thread", 1], beast_hide: ["beast_hide", 1],
    chain_seed: ["chain_seed", 1], plated_scale: ["plated_scale", 1], gale_feather: ["gale_feather", 1],
    oath_ash: ["oath_ash", 1], brookglass_drop: ["brookglass_drop", 1], embercoil_scale: ["embercoil_scale", 1],
    living_moss_clasp: ["living_moss_clasp", 1], starling_pinfeather: ["starling_pinfeather", 1], ironroot_knot: ["ironroot_knot", 1],
    gilded_moth_wing: ["gilded_moth_wing", 1], hollow_moon_sliver: ["hollow_moon_sliver", 1], thornsignet_briar: ["thornsignet_briar", 1],
    delver_crystal: ["delver_crystal", 1], sunward_sigil: ["sunward_sigil", 1], veilthread_knot: ["veilthread_knot", 1],
    stormglass_splinter: ["stormglass_splinter", 1], verdant_seed: ["verdant_seed", 1], nullstone_chip: ["nullstone_chip", 1],
  };
  const roles = {bot: "Bot", gm: "Game master"};

  let roster = [], person = null, bank = false, picked = null, adding = null;
  let drawn = "", dragging = null, busy = false;

  const node = (tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = text;
    return element;
  };
  const kind = slot => slot === "ring2" ? "ring" : slot;
  const isBag = slot => /^\d+$/.test(slot);
  const itemAt = place => person && (place.bank ? person.vault : person.slots)[place.slot];
  const samePlace = (a, b) => a && b && a.bank === b.bank && a.slot === b.slot;

  /* Name, picture, slot and stats of an item. */
  const about = item => {
    const material = materials[item.key];
    const known = itemIndex.get(`${item.key}:${item.tier}`);
    return {
      name: material || !known ? label(item.key) : item.key === "cape" ? "Cape" : known.name,
      picture: material ? material[0] + ".png" : item.key === "cape" ? "cape.png" : known?.icon,
      slot: material ? "" : known?.slot || "",
      stats: known?.stats || {},
    };
  };
  const title = item => about(item).name + (item.count > 1 ? ` ×${item.count}` : "");
  const picture = file => {
    const image = node("img", "invArt");
    image.alt = "";
    image.draggable = false;
    if (file) image.src = "/admin/items/" + encodeURIComponent(file) + "?v=2";
    return image;
  };
  const frame = tier => {
    const image = node("img", "invFrame");
    image.alt = "";
    image.draggable = false;
    image.src = `/admin/inventory/frame_${Math.min(6, Math.max(1, tier))}.webp`;
    return image;
  };

  const post = (path, body) => api(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body),
  });
  const send = async (path, body) => {
    if (busy || !person) return false;
    busy = true;
    let done = false;
    try {
      message((await post(path, {characterId: person.character_id, ...body})).message);
      done = true;
    } catch (error) {
      message(error.message, true);
    }
    busy = false;
    await load();
    return done;
  };
  const edit = body => send("/api/edit-bag", body);
  const from = place => ({bank: place.bank, slot: place.slot, uid: itemAt(place).uid});
  const move = (place, target) => edit({action: "move", ...from(place), toBank: target.bank, to: target.slot});
  /* Put on what is in the bag, take off what is worn. */
  const use = place => {
    if (place.bank) return move(place, {bank: false, slot: ""});
    if (isBag(place.slot) && !about(itemAt(place)).slot) return message("This item cannot be worn.", true);
    return move(place, {bank: false, slot: ""});
  };

  /* ---- List ---- */

  const suspended = row => row.account_suspended ? "Account suspended" : row.suspended ? "Suspended" : "";
  const doing = row => row.online ? row.plan || row.doing || "online" : "offline";
  function list() {
    const text = $("plSearch").value.trim().toLowerCase(), filter = $("plFilter").value;
    const rows = roster.filter(row =>
      (filter === "all" || (filter === "online" ? row.online : filter === "suspended" ? suspended(row) : row.role === filter)) &&
      (row.name.toLowerCase().includes(text) || row.username.toLowerCase().includes(text)))
      .sort((a, b) => b.online - a.online || a.name.localeCompare(b.name));
    $("plCount").textContent = `${rows.length} shown · ${roster.filter(row => row.online).length} online`;
    const box = $("plList"), focused = box.contains(document.activeElement) ? document.activeElement.dataset.id : null;
    box.replaceChildren(...rows.map(row => {
      const button = node("button", "plRow");
      button.type = "button";
      button.dataset.id = row.character_id;
      button.setAttribute("aria-pressed", String(row.character_id === selectedCharacter));
      const words = node("span", "", row.name);
      if (roles[row.role]) words.append(node("em", "role " + row.role, roles[row.role]));
      if (suspended(row)) words.append(node("em", "role out", suspended(row)));
      if (row.username !== row.name) words.append(node("small", "", "@" + row.username));
      words.append(node("small", row.online ? "on" : "", doing(row)));
      button.append(words, node("b", "", Number(row.gold).toLocaleString()));
      button.title = `${label(row.region)} · ${row.gold} gold, ${row.bank_gold} in the bank`;
      button.onclick = () => open(row.character_id);
      return button;
    }));
    if (focused) box.querySelector(`[data-id="${focused}"]`)?.focus({preventScroll: true});
  }

  /* ---- Inventory ---- */

  function cell(place) {
    const item = itemAt(place), button = node("button", "invSlot");
    button.type = "button";
    const name = place.bank ? `Bank slot ${Number(place.slot) + 1}`
      : slotNames[place.slot] || `Bag slot ${Number(place.slot) + 1}`;
    button.setAttribute("aria-label", `${name}: ${item ? title(item) + " T" + item.tier : "empty"}`);
    button.setAttribute("aria-pressed", String(samePlace(place, picked) || samePlace(place, adding)));
    button.append(frame(item?.tier || 1));
    if (item) {
      button.classList.add("tier-" + item.tier);
      button.append(picture(about(item).picture));
      if (item.count > 1) button.append(node("i", "", "×" + item.count));
    } else button.classList.add("free");
    if (slotNames[place.slot] && !place.bank) button.append(node("small", "", slotNames[place.slot]));

    button.onclick = () => {
      picked = item ? place : null;
      adding = item ? null : place;
      draw();
      if (adding) $("invPicker").scrollIntoView({block: "nearest", behavior: "smooth"});
    };
    button.oncontextmenu = event => {
      event.preventDefault();
      if (item) use(place);
    };
    button.onmouseenter = () => { if (item && !dragging) card(button, item); };
    button.onmouseleave = () => { $("invCard").hidden = true; };
    button.draggable = !!item;
    button.ondragstart = event => {
      dragging = place;
      $("invCard").hidden = true;
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", item.key);
    };
    button.ondragend = () => { dragging = null; load(); };
    button.ondragover = event => {
      if (!dragging || samePlace(dragging, place)) return;
      event.preventDefault();
      button.classList.add("target");
    };
    button.ondragleave = () => button.classList.remove("target");
    button.ondrop = event => {
      event.preventDefault();
      button.classList.remove("target");
      const source = dragging;
      dragging = null;
      if (source && itemAt(source) && !samePlace(source, place)) move(source, place);
    };
    return button;
  }

  function card(host, item) {
    const facts = about(item), box = $("invCard");
    const what = facts.slot ? slotNames[facts.slot]?.replace(" I", "") || label(facts.slot) : "Material";
    box.className = "tier-" + item.tier;
    box.replaceChildren(node("b", "", facts.name),
      node("span", "", `T${item.tier} · ${what}${item.count > 1 ? " · ×" + item.count : ""}`));
    for (const [key, value] of Object.entries(facts.stats)) {
      const line = node("p", "", label(key.replace("_percent", "")).replace("Max Hp", "Max HP"));
      const amount = typeof value === "number" ? (value > 0 ? "+" : "") + value + (key.endsWith("percent") ? "%" : "") : label(value);
      line.append(node("i", "", amount));
      box.append(line);
    }
    if (item.craftedBy) box.append(node("small", "", "First crafted by: " + item.craftedBy));
    box.hidden = false;
    const at = host.getBoundingClientRect(), size = box.getBoundingClientRect();
    const left = at.right + 10 + size.width < innerWidth ? at.right + 10 : at.left - size.width - 10;
    box.style.left = Math.max(8, left) + "px";
    box.style.top = Math.max(8, Math.min(at.top, innerHeight - size.height - 8)) + "px";
  }

  function draw() {
    const used = Object.keys(person.slots).filter(isBag).length;
    $("invBagTab").textContent = `Bag ${used} / ${BAG}`;
    $("invBankTab").textContent = `Bank ${Object.keys(person.vault).length} / ${BANK}`;
    $("invBagTab").setAttribute("aria-pressed", String(!bank));
    $("invBankTab").setAttribute("aria-pressed", String(bank));
    $("invGold").textContent = `${Number(person.gold).toLocaleString()} gold · ${Number(person.bank_gold).toLocaleString()} in the bank`;
    $("invCard").hidden = true;
    for (const [id, slots] of Object.entries(sides)) {
      $(id).replaceChildren(...slots.map(slot => cell({bank: false, slot})));
    }
    $("invGrid").replaceChildren(...Array.from({length: bank ? BANK : BAG}, (_, index) => cell({bank, slot: String(index)})));
    $("invGrid").classList.toggle("bank", bank);
    controls();
    picker();
  }

  function controls() {
    const item = picked && itemAt(picked);
    if (!item) picked = null;
    $("invItem").hidden = !item;
    if (!item) return;
    const worn = !picked.bank && !isBag(picked.slot);
    $("invItemName").textContent = `${title(item)} · T${item.tier}`;
    $("invUse").textContent = worn ? "Take off" : "Put on";
    $("invUse").hidden = picked.bank || picked.slot === "main_hand" || (!worn && !about(item).slot);
    $("invShift").textContent = picked.bank ? "Move to bag" : "Move to bank";
    $("invShift").hidden = worn;
    $("invCountLabel").hidden = item.count === 1;
    const count = $("invCount");
    count.max = item.count;
    if (document.activeElement !== count) count.value = item.count;
  }

  /* ---- Adding ---- */

  const catalogue = () => {
    const gear = items.filter(item => item.slot !== "material")
      .map(item => ({key: item.key, tier: item.tier, count: 1}));
    const goods = Object.entries(materials).filter(([key]) => itemIndex.has(key + ":1"))
      .flatMap(([key, [, tier]]) => (itemIndex.has(key + ":2") ? [1, 2, 3, 4, 5] : [tier])
        .map(tier => ({key, tier, count: 1})));
    return [...gear, ...goods];
  };
  function picker() {
    if (adding && itemAt(adding)) adding = null;
    $("invPicker").hidden = !adding;
    if (!adding) return;
    const worn = !adding.bank && slotNames[adding.slot];
    $("invPickerTitle").textContent = worn ? `Add to ${worn}` : `Add to ${adding.bank ? "bank" : "bag"}`;
    choices();
  }
  function choices() {
    if (!adding) return;
    const text = $("invFind").value.trim().toLowerCase(), tier = Number($("invTier").value);
    const worn = !adding.bank && slotNames[adding.slot];
    const rows = catalogue().filter(item => {
      const facts = about(item);
      return (!tier || item.tier === tier) && (!worn || facts.slot === kind(adding.slot)) &&
        (facts.name.toLowerCase().includes(text) || item.key.replaceAll("_", " ").includes(text));
    }).sort((a, b) => a.tier - b.tier || about(a).name.localeCompare(about(b).name));
    $("invChoices").replaceChildren(...rows.map(item => {
      const button = node("button", "invSlot tier-" + item.tier);
      button.type = "button";
      button.setAttribute("aria-label", `Add ${about(item).name} T${item.tier}`);
      const art = picture(about(item).picture);
      art.loading = "lazy";
      button.append(frame(item.tier), art, node("i", "", "T" + item.tier));
      button.onmouseenter = () => card(button, item);
      button.onmouseleave = () => { $("invCard").hidden = true; };
      button.onclick = async () => {
        const amount = materials[item.key] ? Number($("invAmount").value) : 1;
        await edit({action: "add", bank: adding.bank, slot: adding.slot, key: item.key, tier: item.tier, count: amount});
      };
      return button;
    }));
    if (!rows.length) $("invChoices").append(node("p", "", "No item fits here."));
  }

  /* ---- Sheet ---- */

  function sheet() {
    const row = roster.find(row => row.character_id === person.character_id);
    const role = row?.role || "player";
    $("plSheet").hidden = false;
    $("plEmpty").hidden = true;
    $("plName").textContent = person.name;
    if (roles[role]) $("plName").append(node("em", "role " + role, roles[role]));
    if (row && suspended(row)) $("plName").append(node("em", "role out", suspended(row)));
    const health = person.hp == null ? "" : ` · ${person.hp} / ${person.max_hp} health`;
    $("plWhere").textContent = `@${person.username} · ${label(person.region)}${health} · ` +
      (person.online ? row?.plan || person.doing || "online" : "offline");
    $("plKick").hidden = !person.online;
    $("plSuspend").hidden = $("plSuspendAccount").hidden = !row || role === "bot";
    $("plSuspend").textContent = row?.suspended ? "Lift character suspension" : "Suspend character";
    $("plSuspendAccount").textContent = row?.account_suspended ? "Lift account suspension" : "Suspend account";
    $("plRoleLabel").hidden = role === "bot";
    if (document.activeElement !== $("plRole")) $("plRole").value = role;
    $("stats").innerHTML = Object.entries(person.stats || {}).map(([key, value]) => card2(key, value)).join("");
    $("quests").innerHTML = (Array.isArray(person.quests) ? person.quests : [])
      .map(quest => `<span class="chip">${esc(label(quest.questId))} · ${esc(quest.state)}</span>`).join("") ||
      `<span class="chip">No quests</span>`;
    renderLog("plOrders", person.orders || [], order =>
      `${order.sell ? "Sells" : "Wants"} ${order.count} ${about(order).name} T${order.tier} for ${order.price} gold each`);
  }
  const card2 = (key, value) => `<div class="card"><b>${esc(label(key).replace("Hp", "HP"))}</b><span>${esc(value)}</span></div>`;

  let request = 0;
  async function load() {
    const id = selectedCharacter, mine = ++request;
    if (!id) return;
    try {
      const query = "?characterId=" + id;
      const [found, gold, actions] = await Promise.all([
        api("/api/character?id=" + id), api("/api/gold-ledger" + query), api("/api/action-log" + query)]);
      if (mine !== request || id !== selectedCharacter || !found.character?.character_id) return;
      person = found.character;
      person.slots ||= {};
      person.vault ||= {};
      sheet();
      const time = row => new Date(row.created_at).toLocaleTimeString();
      renderLog("plActions", actions, row => `${time(row)} · ${label(row.action)}` +
        (["admin_rename", "admin_suspend", "admin_unsuspend"].includes(row.action) ? ` · ${row.details}` : ""));
      renderLog("plLedger", gold, row => `${time(row)} · ${row.delta > 0 ? "+" : ""}${row.delta} · ${label(row.reason)}` +
        (row.currency === "bank_gold" ? " (bank)" : ""));
      /* Redrawing would drop a drag or the pointer's item card. */
      const state = JSON.stringify([id, person.slots, person.vault, person.gold, person.bank_gold]);
      if (state !== drawn && !dragging) {
        drawn = state;
        draw();
      }
    } catch (error) {
      message(error.message, true);
    }
  }

  function open(id) {
    if (id !== selectedCharacter) {
      picked = adding = null;
      bank = false;
      drawn = "";
      $("plNames").hidden = true;
    }
    selectedCharacter = id;
    list();
    return load();
  }

  /* Opens the page of a character, by id or by account name. */
  window.openPlayer = who => {
    const row = roster.find(row => row.character_id === who || row.username === who);
    if (!row) return message("This bot has not joined yet.", true);
    $("plSearch").value = "";
    $("plFilter").value = "all";
    location.hash = "players";
    open(row.character_id);
  };
  window.renderRoster = rows => {
    roster = rows;
    list();
    if (location.hash === "#players") load();
  };

  $("plSearch").oninput = $("plFilter").onchange = list;
  $("invBagTab").onclick = () => { bank = false; draw(); };
  $("invBankTab").onclick = () => { bank = true; draw(); };
  $("invUse").onclick = () => use(picked);
  $("invShift").onclick = () => move(picked, {bank: !picked.bank, slot: ""});
  $("invRemove").onclick = () => {
    const item = itemAt(picked), count = item.count === 1 ? 1 : Number($("invCount").value);
    if (!Number.isInteger(count) || count < 1 || count > item.count) return message(`Choose 1 to ${item.count}.`, true);
    const what = (count > 1 ? count + " " : "") + about(item).name;
    if (confirm(`Remove ${what} from ${person.name}? It cannot be brought back.`)) {
      edit({action: "remove", ...from(picked), count});
    }
  };
  $("invFind").oninput = $("invTier").onchange = choices;
  $("invPickerClose").onclick = () => { adding = null; draw(); };
  $("giveGold").onsubmit = async event => {
    event.preventDefault();
    const field = event.target.elements.amount;
    if (await send("/api/give-gold", {amount: Number(field.value)})) field.value = "";
  };
  $("plRole").onchange = async () => {
    try {
      message((await post("/api/set-role", {accountId: person.account_id, role: $("plRole").value})).message);
    } catch (error) {
      message(error.message, true);
    }
    $("plRole").blur();
    refresh();
  };
  $("plKick").onclick = async () => {
    if (confirm(`Kick ${person.name}? They can sign in again.`) && await send("/api/disconnect", {})) refresh();
  };
  const suspend = async wholeAccount => {
    const row = roster.find(row => row.character_id === person.character_id);
    const now = !(wholeAccount ? row.account_suspended : row.suspended);
    const who = wholeAccount ? `the account @${person.username} with all its characters` : person.name;
    if (now && !confirm(`Suspend ${who}? They leave the game at once and cannot come back until you lift it.`)) return;
    if (await send("/api/suspend", {wholeAccount, suspended: now})) refresh();
  };
  $("plSuspend").onclick = () => suspend(false);
  $("plSuspendAccount").onclick = () => suspend(true);
  $("plRename").onclick = () => {
    const form = $("plNames"), bot = roster.find(row => row.character_id === person.character_id)?.role === "bot";
    form.elements.name.value = person.name;
    form.elements.username.value = person.username;
    $("plAccount").hidden = bot;
    $("plNamesHelp").textContent = bot
      ? "The bot leaves for up to a minute and comes back with its new name."
      : "The character name is above the head and on crafted items. The account name is in chat, and it is what they sign in with, so tell them if you change it.";
    form.hidden = !form.hidden;
    if (!form.hidden) form.elements.name.select();
  };
  $("plNamesCancel").onclick = () => { $("plNames").hidden = true; };
  $("plNames").onsubmit = async event => {
    event.preventDefault();
    const fields = event.target.elements;
    if (await send("/api/rename", {name: fields.name.value, username: fields.username.value})) {
      $("plNames").hidden = true;
      refresh();
    }
  };
})();
