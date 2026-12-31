"use strict";
/* Items page: filter by tier and type, pick an item from the grid, change its
   numbers or its JSON. Both sides show the same draft. */
(() => {
  const types = [
    ["all", "All", () => true],
    ["weapon", "Weapons", item => item.slot === "main_hand" && !item.stats.resource_type],
    ["off_hand", "Shields"],
    ["armor", "All armor", item => ["helmet", "chest", "legs", "boots"].includes(item.slot)],
    ["helmet", "Helmets"],
    ["chest", "Chest"],
    ["legs", "Legs"],
    ["boots", "Boots"],
    ["neck", "Amulets"],
    ["ring", "Rings"],
    ["back", "Wings"],
    ["tool", "Tools", item => !!item.stats.resource_type],
  ];
  const units = {gather_speed_ms: "ms", lifesteal: "%"};
  const unit = stat => units[stat] || (stat.endsWith("_percent") ? "%" : "");
  const statName = stat => stat === "max_hp" ? "Health" : stat === "base_regen" ? "Health regeneration"
    : label(stat.replace(/_percent$|_ms$/, ""));
  const statText = stat => statName(stat) + (unit(stat) ? ` (${unit(stat)})` : "");

  let tier = "1", type = "weapon", picked = null, known = [], saving = false;
  /* Unsaved text by item, so looking at another item loses nothing. */
  const drafts = new Map();

  const node = (tag, name, text) => {
    const element = document.createElement(tag);
    if (name) element.className = name;
    if (text != null) element.textContent = text;
    return element;
  };
  const id = item => `${item.key}:${item.tier}`;
  const current = () => itemIndex.get(picked);
  const matches = item => {
    const [slot, , test] = types.find(row => row[0] === type);
    return test ? test(item) : item.slot === slot;
  };
  /* The item the way it stands in the file. */
  const saved = item => {
    const row = {id: item.id, name: item.name, stats: item.stats};
    if (item.attack) row.attack = item.attack;
    if (item.skill) row.skill = item.skill;
    if (item.passives?.length) row.passives = item.passives;
    return row;
  };
  const write = value => JSON.stringify(value, null, 2);
  const text = item => drafts.get(id(item)) ?? write(saved(item));

  function parse(source) {
    let value;
    try {
      value = JSON.parse(source);
    } catch (error) {
      return {error: "This is not valid JSON yet: " + error.message};
    }
    const plain = part => part && typeof part === "object" && !Array.isArray(part);
    if (!plain(value)) return {error: "The JSON must be one object in { }."};
    if (!plain(value.stats)) return {error: '"stats" must be an object in { }.'};
    return {value};
  }

  function tabs(box, rows, chosen, choose) {
    box.replaceChildren(...rows.map(([key, title]) => {
      const button = node("button", "", title);
      button.type = "button";
      button.setAttribute("aria-pressed", String(key === chosen));
      button.onclick = () => {
        choose(key);
        filters();
        grid();
        [...box.children].find(tab => tab.getAttribute("aria-pressed") === "true")?.focus();
      };
      return button;
    }));
  }
  function filters() {
    const tiers = [["all", "All tiers"], ...[1, 2, 3, 4, 5, 6].map(n => [String(n), "Tier " + n])];
    tabs($("eqTiers"), tiers, tier, key => tier = key);
    tabs($("eqTypes"), types, type, key => type = key);
  }

  function grid() {
    const gear = items.filter(item => item.slot !== "material" && item.key !== "cape");
    const rows = gear.filter(item => (tier === "all" || String(item.tier) === tier) && matches(item));
    $("eqCount").textContent = `${rows.length} item${rows.length === 1 ? "" : "s"}` +
      (drafts.size ? ` · ${drafts.size} with unsaved changes` : "");
    const box = $("eqGrid"), scroll = box.scrollTop;
    const focused = box.contains(document.activeElement) ? document.activeElement.dataset.id : null;
    box.replaceChildren(...rows.map(item => {
      const button = node("button", "eqItem"), art = node("span", "eqArt");
      button.type = "button";
      button.dataset.id = id(item);
      button.setAttribute("aria-pressed", String(id(item) === picked));
      const frame = node("img", "invFrame"), icon = node("img", "eqIcon");
      frame.alt = icon.alt = "";
      frame.src = `/admin/inventory/frame_${item.tier}.webp`;
      if (item.icon) icon.src = "/admin/items/" + encodeURIComponent(item.icon) + "?v=2";
      art.append(frame, icon, node("b", `tier tier${item.tier}`, "T" + item.tier));
      button.append(art, node("span", "eqName", label(item.key)));
      if (drafts.has(id(item))) button.append(node("i", "eqDot", "unsaved"));
      const stats = Object.entries(item.stats).filter(([stat]) => stat !== "resource_type");
      button.title = [item.name, ...stats.map(([stat, value]) => `${statText(stat)}: ${value}`)].join("\n");
      button.onclick = () => { picked = id(item); grid(); edit(); };
      return button;
    }));
    if (!rows.length) {
      box.append(node("p", "", type === "back" ? "Wings only exist in tier 6." : "Nothing here."));
    }
    box.scrollTop = scroll;
    if (focused) box.querySelector(`[data-id="${focused}"]`)?.focus({preventScroll: true});
  }

  /* Keep the draft, or drop it when it says the same as the file. */
  function keep(source) {
    const item = current(), had = drafts.has(picked);
    const {value} = parse(source);
    if (value && write(value) === write(saved(item))) drafts.delete(picked);
    else drafts.set(picked, source);
    if (had !== drafts.has(picked)) grid();
    state();
  }
  function change(edit) {
    const {value} = parse($("eqJson").value);
    if (!value) return;
    edit(value);
    $("eqJson").value = write(value);
    keep($("eqJson").value);
  }

  function state() {
    const item = current(), {value, error} = parse($("eqJson").value), changed = drafts.has(picked);
    const numbers = !error && Object.entries(value.stats)
      .find(([stat, number]) => stat !== "resource_type" && !Number.isInteger(number));
    const problem = error || (numbers ? `${statName(numbers[0])} needs a whole number.` : "");
    $("eqFeedback").textContent = !item.editable ? "Wings are only for looks and cannot be edited."
      : problem || (changed ? "Not saved yet." : "");
    $("eqFeedback").classList.toggle("invalid", !!problem);
    $("eqSave").disabled = saving || !item.editable || !changed || !!problem;
    $("eqUndo").disabled = saving || !changed;
  }

  /* The number fields, from the JSON as it is now. */
  function fields() {
    const item = current(), {value} = parse($("eqJson").value);
    $("eqFields").disabled = !item.editable || !value;
    if (!value) return;
    if (document.activeElement !== $("eqName")) $("eqName").value = value.name ?? "";
    const tool = item.stats.resource_type;
    $("eqStats").replaceChildren(...Object.entries(value.stats).filter(([stat]) => stat !== "resource_type")
      .map(([stat, number]) => {
        const row = node("div", "eqStat"), title = node("label", "", statText(stat)), input = node("input");
        input.type = "number";
        input.step = "1";
        input.value = number;
        input.dataset.stat = stat;
        input.oninput = () => change(next => next.stats[stat] = input.value === "" ? null : Number(input.value));
        title.append(input);
        row.append(title);
        if (!(tool && stat.startsWith("gather_"))) {
          const remove = node("button", "", "Remove");
          remove.type = "button";
          remove.setAttribute("aria-label", `Remove ${statName(stat)}`);
          remove.onclick = () => { change(next => delete next.stats[stat]); fields(); $("eqAdd").focus(); };
          row.append(remove);
        }
        return row;
      }));
    if (!$("eqStats").children.length) $("eqStats").append(node("p", "", "No properties yet."));
    const free = known.filter(stat => !(stat in value.stats));
    $("eqAdd").replaceChildren(new Option("Add a property…", ""), ...free.map(stat => new Option(statText(stat), stat)));
  }

  function edit() {
    const item = current();
    $("eqEmpty").hidden = !!item;
    $("eqEditor").hidden = !item;
    if (!item) return;
    $("eqTitle").textContent = label(item.key);
    $("eqTier").textContent = "Tier " + item.tier;
    $("eqTier").className = "tier tier" + item.tier;
    $("eqPicture").src = item.icon ? "/admin/items/" + encodeURIComponent(item.icon) + "?v=2" : "";
    $("eqJson").value = text(item);
    $("eqJson").readOnly = !item.editable;
    fields();
    state();
  }

  async function save() {
    const item = current(), key = picked, {value} = parse($("eqJson").value);
    if (!value || saving) return;
    saving = true;
    state();
    try {
      const reply = await api("/api/edit-item", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({key: item.key, tier: item.tier, item: value})});
      drafts.delete(key);
      saving = false;
      await loadItems();
      message(reply.message);
    } catch (error) {
      saving = false;
      if (picked === key) {
        state();
        $("eqFeedback").textContent = error.message;
        $("eqFeedback").classList.add("invalid");
      }
      message(error.message, true);
    }
  }

  $("eqName").oninput = () => change(next => next.name = $("eqName").value);
  $("eqAdd").onchange = () => {
    const stat = $("eqAdd").value;
    if (!stat) return;
    change(next => next.stats[stat] = 0);
    fields();
    $("eqStats").querySelector(`[data-stat="${stat}"]`)?.select();
  };
  $("eqJson").oninput = () => { keep($("eqJson").value); fields(); };
  $("eqSave").onclick = save;
  $("eqUndo").onclick = () => { drafts.delete(picked); grid(); edit(); };
  window.addEventListener("beforeunload", event => { if (drafts.size) event.preventDefault(); });

  window.renderItems = () => { grid(); edit(); };
  filters();
  api("/api/edit-item").then(found => { known = found.stats; if (current()) fields(); })
    .catch(error => message(error.message, true));
  if (items.length) window.renderItems();
})();
