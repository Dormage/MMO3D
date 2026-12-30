/* Quest authoring is intentionally a form over one JSON object, not a scripting language. */
(() => {
let questData = {}, quests = {}, npcs = [], items = [], monsters = [], resources = [], voiceRows = [];
let questRevision = 0, editingQuest = null;
const objectiveFields = {
  collect: ["item", "tier", "count", "consume"],
  kill: ["monster", "count", "region"],
  deliver: ["to", "item", "tier", "count", "dialogue"],
  craft: ["item", "tier", "count"],
  gather: ["resource", "count", "region"],
  talk: ["to", "dialogue"],
  quest: ["quest"]
};
const typeLabels = {
  collect: "Collect items", kill: "Kill monsters", deliver: "Deliver to an NPC",
  craft: "Craft an item", gather: "Gather wood or ore", talk: "Talk to an NPC",
  quest: "Complete another quest"
};

function option(select, pairs, selected) {
  const wanted = new Set(Array.isArray(selected) ? selected.map(String) : [String(selected ?? "")]);
  select.replaceChildren();
  for (const [value, text] of pairs) {
    const entry = document.createElement("option");
    entry.value = value;
    entry.textContent = text;
    entry.selected = wanted.has(value);
    select.appendChild(entry);
  }
}

function regions() {
  return [...new Set(npcs.map(n => n.region))].sort();
}

function npcPairs(region = "") {
  return npcs.filter(n => !region || n.region === region).map(n => [`${n.region}:${n.id}`, `${label(n.region)} — ${n.label}`]);
}

function populateSelectors() {
  const allRegions = regions();
  const regionPairs = allRegions.map(r => [r, label(r)]);
  for (const id of ["questGiverRegion", "questTurninRegion"]) option($(id), regionPairs, allRegions[0]);
  for (const id of ["questGiverNpc", "questTurninNpc"]) fillNpc(id, allRegions[0], "");
  for (const id of ["questGiverRegion", "questTurninRegion"]) $(id).onchange = () =>
    fillNpc(id === "questGiverRegion" ? "questGiverNpc" : "questTurninNpc", $(id).value, "");
}

function fillNpc(id, region, selected) {
  option($(id), npcs.filter(n => n.region === region).map(n => [String(n.id), n.label]), String(selected));
}

function renderQuestList(selected) {
  const select = $("questSelect");
  const rows = [["", "New quest"]].concat(Object.keys(quests).map(id => {
    const count = Number(questData.active?.[id] || 0);
    return [id, `${quests[id].title || id} · ${id}${count ? " · " + count + " active" : ""}${quests[id].active === false ? " · archived" : ""}`];
  }));
  option(select, rows, selected || "");
  select.value = selected || "";
}

function refreshRequires(selected) {
  const id = $("questId").value;
  const rows = Object.keys(quests).filter(key => key !== id).map(key => [key, `${quests[key].title || key} · ${key}`]);
  option($("questRequires"), rows, selected || []);
}

function addObjective(data = {}) {
  const row = document.createElement("div");
  row.className = "questRow objective";
  row.innerHTML = `
    <div class="questGrid">
      <label>Objective ID<input class="objId" maxlength="48"></label>
      <label>Type<select class="objType"></select></label>
    </div>
    <label>Progress label<input class="objLabel" maxlength="160"></label>
    <div class="questGrid">
      <label data-field="item">Item<select class="objItem"></select></label>
      <label data-field="tier">Tier<select class="objTier"></select></label>
      <label data-field="count">Count<input class="objCount" type="number" min="1" max="999" value="1"></label>
      <label data-field="monster">Monster<select class="objMonster"></select></label>
      <label data-field="resource">Resource<select class="objResource"></select></label>
      <label data-field="region">Region<select class="objRegion"></select></label>
      <label data-field="to">Target NPC<select class="objTo"></select></label>
      <label data-field="quest">Target quest<select class="objQuest"></select></label>
    </div>
    <label data-field="consume"><input class="objConsume" type="checkbox" checked> Consume at turn-in</label>
    <label data-field="dialogue">Objective line (recorded once)<textarea class="objDialogue" maxlength="600" rows="2"></textarea></label>
    <button type="button" class="objRemove">Remove objective</button>`;
  $("questObjectives").appendChild(row);
  const itemPairs = [["", "Choose item"], ...items.map(i => [i.key, `${i.label} · ${i.key}`])];
  setOptions(row.querySelector(".objType"), Object.entries(typeLabels), data.type || "collect");
  setOptions(row.querySelector(".objItem"), itemPairs, data.item || "");
  setOptions(row.querySelector(".objTier"), [["", "Any tier"], ...[1, 2, 3, 4, 5, 6].map(t => [String(t), "Tier " + t])], data.tier ? String(data.tier) : "");
  setOptions(row.querySelector(".objMonster"), monsters.map(m => [m.key, `${m.label} · ${m.key}`]), data.monster || "");
  setOptions(row.querySelector(".objResource"), resources.map(r => [r.key, r.label]), data.resource || "wood");
  setOptions(row.querySelector(".objRegion"), [["", "Any region"], ...regions().map(r => [r, label(r)])], data.region || "");
  setOptions(row.querySelector(".objTo"), npcPairs(), data.to ? `${data.to.region}:${data.to.npc}` : "");
  setOptions(row.querySelector(".objQuest"), Object.keys(quests).map(q => [q, quests[q].title || q]), data.quest || "");
  row.querySelector(".objId").value = data.id || `step_${$("questObjectives").children.length}`;
  row.querySelector(".objLabel").value = data.label || "";
  row.querySelector(".objCount").value = data.count || 1;
  row.querySelector(".objConsume").checked = data.consume !== false;
  row.querySelector(".objDialogue").value = data.dialogue?.text || "";
  row.querySelector(".objType").onchange = () => updateObjective(row);
  row.querySelector(".objRemove").onclick = () => row.remove();
  updateObjective(row);
  return row;
}

function setOptions(select, rows, selected) {
  option(select, rows, selected);
  if (select.value !== String(selected ?? "") && !Array.from(select.options).some(o => o.value === String(selected ?? "")))
    select.selectedIndex = 0;
}

function updateObjective(row) {
  const show = new Set(["id", "type", "label", ...(objectiveFields[row.querySelector(".objType").value] || [])]);
  for (const field of row.querySelectorAll("[data-field]")) field.hidden = !show.has(field.dataset.field);
}

function addReward(data = {}) {
  const row = document.createElement("div");
  row.className = "questRow reward";
  row.innerHTML = `
    <div class="questGrid">
      <label>Item<select class="rewardItem"></select></label>
      <label>Tier<select class="rewardTier"></select></label>
      <label>Count<input class="rewardCount" type="number" min="1" max="99" value="1"></label>
    </div>
    <button type="button" class="rewardRemove">Remove reward</button>`;
  $("questRewards").appendChild(row);
  setOptions(row.querySelector(".rewardItem"), items.map(i => [i.key, `${i.label} · ${i.key}`]), data.key || "");
  setOptions(row.querySelector(".rewardTier"), [1, 2, 3, 4, 5, 6].map(t => [String(t), "Tier " + t]), data.tier ? String(data.tier) : "1");
  row.querySelector(".rewardCount").value = data.count || 1;
  row.querySelector(".rewardRemove").onclick = () => row.remove();
}

function addMarketReward(data = {}) {
  const row = document.createElement("div");
  row.className = "questRow reward";
  row.innerHTML = `
    <div class="questGrid">
      <label>Random item<select class="marketKind"></select></label>
      <label>From tier<select class="marketLowest"></select></label>
      <label>To tier<select class="marketHighest"></select></label>
    </div>
    <button type="button" class="rewardRemove">Remove reward</button>`;
  $("questMarketRewards").appendChild(row);
  const tiers = [1, 2, 3, 4, 5, 6].map(t => [String(t), "Tier " + t]);
  setOptions(row.querySelector(".marketKind"), [["any", "Any gear"], ["weapon", "Weapon"]], data.weapon ? "weapon" : "any");
  setOptions(row.querySelector(".marketLowest"), tiers, String(data.lowest || 1));
  setOptions(row.querySelector(".marketHighest"), tiers, String(data.highest || data.lowest || 1));
  row.querySelector(".rewardRemove").onclick = () => row.remove();
}

function readNpc(value) {
  const [region, npc] = String(value || "").split(":");
  return { region, npc: Number(npc) };
}

function questFromForm() {
  const objectives = [...$("questObjectives").children].map(row => {
    const type = row.querySelector(".objType").value;
    const out = {
      id: row.querySelector(".objId").value.trim(),
      type,
      label: row.querySelector(".objLabel").value.trim()
    };
    const item = row.querySelector(".objItem").value;
    const tier = row.querySelector(".objTier").value;
    const count = Number(row.querySelector(".objCount").value || 1);
    if (type === "collect" || type === "craft") Object.assign(out, { item, count: Number(row.querySelector(".objCount").value || 1) });
    if (["collect", "craft", "kill", "gather", "deliver"].includes(type) && tier) out.tier = Number(tier);
    if (type === "collect") out.consume = row.querySelector(".objConsume").checked;
    if (type === "kill" || type === "gather") {
      if (row.querySelector(".objRegion").value) out.region = row.querySelector(".objRegion").value;
      out.count = count;
    }
    if (type === "kill") out.monster = row.querySelector(".objMonster").value;
    if (type === "gather") out.resource = row.querySelector(".objResource").value;
    if (type === "deliver" || type === "talk") {
      out.to = readNpc(row.querySelector(".objTo").value);
      const text = row.querySelector(".objDialogue").value.trim();
      if (text) out.dialogue = { text };
    }
    if (type === "deliver") {
      out.count = count;
      if (item) Object.assign(out, { item, count });
      if (tier) out.tier = Number(tier);
    }
    if (type === "quest") out.quest = row.querySelector(".objQuest").value;
    return out;
  });
  const rewards = [...$("questRewards").children].map(row => ({
    key: row.querySelector(".rewardItem").value,
    tier: Number(row.querySelector(".rewardTier").value || 1),
    count: Number(row.querySelector(".rewardCount").value || 1)
  }));
  const market = [...$("questMarketRewards").children].map(row => ({
    weapon: row.querySelector(".marketKind").value === "weapon",
    lowest: Number(row.querySelector(".marketLowest").value),
    highest: Number(row.querySelector(".marketHighest").value)
  }));
  const twin = quests[editingQuest]?.same_as;
  return {
    ...(twin ? { same_as: twin } : {}),
    title: $("questTitle").value.trim(),
    summary: $("questSummary").value.trim(),
    active: $("questActive").checked,
    giver: readNpc(`${$("questGiverRegion").value}:${$("questGiverNpc").value}`),
    turnin: readNpc(`${$("questTurninRegion").value}:${$("questTurninNpc").value}`),
    requires: [...$("questRequires").selectedOptions].map(o => o.value),
    ...($("questOnce").checked ? { once_per_account: true } : {}),
    ordered: $("questOrdered").checked,
    objectives,
    rewards: { gold: Number($("questRewardGold").value || 0), items: rewards, ...(market.length ? { market } : {}) },
    dialogue: {
      offer: { text: $("dialogueOffer").value.trim() },
      progress: { text: $("dialogueProgress").value.trim() },
      turnin: { text: $("dialogueTurnin").value.trim() },
      done: { text: $("dialogueDone").value.trim() }
    }
  };
}

function renderForm(def, id) {
  editingQuest = id || null;
  $("questId").value = id || "new_quest";
  $("questId").readOnly = Boolean(id && quests[id]);
  $("questTitle").value = def.title || "";
  $("questSummary").value = def.summary || "";
  $("questActive").checked = def.active !== false;
  $("questOrdered").checked = Boolean(def.ordered);
  $("questOnce").checked = Boolean(def.once_per_account);
  setRegionNpc("questGiver", def.giver);
  setRegionNpc("questTurnin", def.turnin);
  refreshRequires(def.requires || []);
  $("questObjectives").replaceChildren();
  for (const objective of def.objectives || []) addObjective(objective);
  if (!(def.objectives || []).length) addObjective();
  $("questRewards").replaceChildren();
  for (const reward of def.rewards?.items || []) addReward(reward);
  $("questMarketRewards").replaceChildren();
  for (const reward of def.rewards?.market || []) addMarketReward(reward);
  $("questRewardGold").value = def.rewards?.gold ?? 0;
  $("dialogueOffer").value = def.dialogue?.offer?.text || "";
  $("dialogueProgress").value = def.dialogue?.progress?.text || "";
  $("dialogueTurnin").value = def.dialogue?.turnin?.text || "";
  $("dialogueDone").value = def.dialogue?.done?.text || "";
  renderVoice();
}

function setRegionNpc(prefix, ref) {
  const region = ref?.region || regions()[0] || "town";
  const regionSelect = $(prefix + "Region");
  option(regionSelect, regions().map(r => [r, label(r)]), region);
  fillNpc(prefix + "Npc", region, ref?.npc ?? "");
}

function newQuest() {
  let id = "new_quest", n = 2;
  while (quests[id]) id = "new_quest_" + n++;
  renderQuestList("");
  renderForm({ active: true, giver: { region: regions()[0] || "town", npc: npcs[0]?.id || 0 },
    turnin: { region: regions()[0] || "town", npc: npcs[0]?.id || 0 }, objectives: [] }, id);
}

async function loadQuests(selectId) {
  try {
    questData = await api("/api/quests");
    quests = questData.quests || {};
    npcs = questData.npcs || [];
    items = questData.items || [];
    monsters = questData.monsters || [];
    resources = questData.resources || [];
    voiceRows = questData.voice || [];
    questRevision = questData.revision;
    $("questRevision").textContent = `Library revision ${questRevision}`;
    populateSelectors();
    let selected = selectId ?? (editingQuest && quests[editingQuest] ? editingQuest : "");
    if (!selected && Object.keys(quests).length) selected = Object.keys(quests)[0];
    renderQuestList(selected);
    if (selected && quests[selected]) renderForm(quests[selected], selected);
    else newQuest();
  } catch (error) { message(error.message, true); }
}

function renderVoice() {
  const target = $("questId").value;
  const rows = voiceRows.filter(v => v.quest === target);
  $("questVoice").replaceChildren();
  if (!rows.length) {
    $("questVoice").textContent = "No dialogue slots yet.";
    return;
  }
  for (const row of rows) {
    const div = document.createElement("div");
    div.className = "voice" + (row.runtime_present ? " ready" : "");
    div.innerHTML = `<b>${esc(row.slot)} · ${esc(row.speaker_label || "Speaker")}</b>
      <small>${row.runtime_present ? "Runtime file present" : "Missing runtime file"}${row.source_present ? " · raw recording present" : " · no raw recording"}</small>
      <small>${esc(row.text)}</small>
      <small>${esc(row.runtime)}</small>`;
    if (row.runtime_present) {
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.preload = "none";
      audio.src = `/api/quest-voice?quest=${encodeURIComponent(row.quest)}&slot=${encodeURIComponent(row.slot)}`;
      div.appendChild(audio);
    }
    $("questVoice").appendChild(div);
  }
}

function downloadVoiceSheet() {
  const target = $("questId").value;
  const rows = voiceRows.filter(v => v.quest === target);
  const chosen = rows.length ? rows : voiceRows;
  const quote = value => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = [
    ["quest", "slot", "speaker", "text", "source_file", "raw_exists", "runtime_exists"],
    ...chosen.map(v => [v.quest, v.slot, v.speaker_label, v.text, v.source, v.source_present, v.runtime_present])
  ].map(row => row.map(quote).join(",")).join("\r\n");
  const anchor = document.createElement("a");
  anchor.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" }));
  anchor.download = `${target || "quests"}-voice.csv`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(anchor.href), 1000);
}

function promptText() {
  const refs = {
    npcs: npcs.map(n => `${n.region}:${n.id} ${n.label}`),
    items: items.map(i => `${i.key} ${i.label}`),
    monsters: monsters.map(m => `${m.key} ${m.label}`),
    resources: resources.map(r => `${r.key} ${r.label}`)
  };
  return `You are authoring one quest for the MMO3D2 game. Return only one JSON object, no markdown or explanation.

The fixed schema is:
{"title":"","summary":"","active":true,"giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,"objectives":[{"id":"step_1","type":"collect","label":"","item":"straight_guard","tier":1,"count":5,"consume":true}],"rewards":{"gold":0,"items":[{"key":"razor_fang","tier":1,"count":1}]},"dialogue":{"offer":{"text":""},"progress":{"text":""},"turnin":{"text":""},"done":{"text":""}}}

Allowed objective types and fields:
- collect: item, optional tier, count, consume (true/false)
- kill: monster, count, optional region
- deliver: to {region,npc}, optional item, optional tier, count, optional dialogue {text}
- craft: item, optional tier, count
- gather: resource (wood or ore), count, optional region
- talk: to {region,npc}, optional dialogue {text}
- quest: quest (another quest id)
Use only the NPCs, items, monsters and resources listed below. Every quest needs all four dialogue texts, and each is a single static line that a human will record once. Do not use braces, placeholders, formatting codes or branching dialogue. Keep the tone short and funny. Dialogue may only mention the actual reward or objective counts.

Available references:
${JSON.stringify(refs, null, 2)}

Current form (may be incomplete; you can use it as a starting point):
${JSON.stringify(questFromForm(), null, 2)}`;
}

function fillPrompt() {
  $("questPrompt").value = promptText();
}

async function importQuestJson() {
  try {
    const parsed = JSON.parse($("questImport").value);
    const def = parsed.quest && typeof parsed.quest === "object" ? parsed.quest : parsed;
    if (!def || typeof def !== "object" || Array.isArray(def)) throw new Error("Paste one quest JSON object.");
    const id = parsed.quest && parsed.id ? String(parsed.id) : (parsed.id && typeof parsed.quest !== "object" ? String(parsed.id) : undefined);
    if (id && !quests[id]) $("questId").readOnly = false;
    if (id) $("questId").value = id;
    renderForm(def, id || (quests[$("questId").value] ? $("questId").value : $("questId").value));
    $("questId").readOnly = Boolean(quests[$("questId").value]);
    message("Quest JSON loaded into the form. Review it, then save.");
  } catch (error) { message(error.message, true); }
}

$("questSelect").onchange = () => {
  const id = $("questSelect").value;
  if (!id) newQuest();
  else if (quests[id]) renderForm(quests[id], id);
};
$("questNew").onclick = newQuest;
$("questReload").onclick = () => loadQuests($("questSelect").value);
$("questAddObjective").onclick = () => addObjective();
$("questAddReward").onclick = () => addReward();
$("questAddMarketReward").onclick = () => addMarketReward();
$("questVoiceSheet").onclick = downloadVoiceSheet;
$("questDraftPrompt").onclick = fillPrompt;
$("questCopyPrompt").onclick = async () => {
  fillPrompt();
  try { await navigator.clipboard.writeText($("questPrompt").value); message("Authoring prompt copied."); }
  catch { message("Prompt shown; copy it from the text box."); }
};
$("questImportButton").onclick = importQuestJson;
$("questForm").onsubmit = async event => {
  event.preventDefault();
  try {
    const id = $("questId").value.trim();
    if (!id) throw new Error("Quest ID is required.");
    if (!$("questTitle").value.trim()) throw new Error("Quest title is required.");
    const result = await api("/api/quests/save", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, revision: questRevision, quest: questFromForm() })
    });
    message("Saved quest " + id + ".");
    await loadQuests(id);
  } catch (error) { message(error.message, true); }
};

if (location.hash.slice(1) === "quests") loadQuests();
window.addEventListener("hashchange", () => { if (location.hash.slice(1) === "quests") loadQuests(); });
})();
