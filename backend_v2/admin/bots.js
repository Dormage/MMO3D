(() => {
  const root = $("botPage");
  const form = $("botForm");
  let data = null;

  const post = async change => {
    try {
      const result = await api("/api/bots/change", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(change),
      });
      message(result.message);
    } catch (error) {
      message(error.message, true);
    }
    await load();
  };

  const fill = (select, options) => {
    // An open list would close if it were rebuilt.
    if (select.options.length === options.length
      && options.every(([value], index) => select.options[index].value === value)) return;
    const before = select.value;
    select.replaceChildren(...options.map(([value, text]) => new Option(text, value)));
    if (options.some(([value]) => value === before)) select.value = before;
  };

  const fillMaps = () => {
    const kind = data.kinds.find(kind => kind.key === form.elements.kind.value);
    fill(form.elements.region, kind.maps.map(map => [map, label(map)]));
  };

  const button = (text, click) => {
    const element = document.createElement("button");
    element.type = "button";
    element.textContent = text;
    element.onclick = click;
    return element;
  };

  const state = (group, bot) => {
    if (bot.online) return bot.activity || "playing";
    if (!group.running) return "stopped";
    return bot.activity || "waiting for the bot program";
  };

  const groupView = group => {
    const kind = data.kinds.find(kind => kind.key === group.kind);
    const online = group.bots.filter(bot => bot.online).length;
    const section = document.createElement("section");
    section.className = "botGroup";
    const bar = document.createElement("div");
    bar.className = "toolbar";
    const title = document.createElement("h3");
    title.textContent = `${kind?.name ?? label(group.kind)} · ${label(group.region)}`;
    const facts = document.createElement("span");
    facts.textContent = `Home: ${label(group.home)} · ${online} of ${group.bots.length} online`;
    bar.append(title, facts,
      button(group.running ? "Stop" : "Start",
        () => post({action: "run", group: group.id, running: !group.running})),
      button("Remove", () => post({action: "remove", group: group.id})));
    const wrap = document.createElement("div");
    wrap.className = "table-wrap";
    const table = document.createElement("table");
    table.createTHead().innerHTML =
      "<tr><th>Name</th><th>Doing</th><th>Map</th><th>Gold</th></tr>";
    const body = table.createTBody();
    for (const bot of group.bots) {
      addRow(body, [bot.name, state(group, bot), bot.region ? label(bot.region) : "—",
        bot.gold ?? "—"], () => window.openPlayer(bot.name));
    }
    wrap.append(table);
    section.append(bar, wrap);
    return section;
  };

  const render = () => {
    const status = $("botStatus");
    const running = data.groups.some(group => group.running);
    if (!data.enabled) {
      status.textContent = "Bots are off. Start the server with --bot-key-file to allow them.";
    } else if (data.connected) {
      status.textContent = "The bot program is running.";
    } else {
      status.textContent = "The bot program is not running. Start it with ./bots/run.sh.";
    }
    status.classList.toggle("warning", !data.connected);
    $("botStop").disabled = !running;

    fill(form.elements.kind, data.kinds.map(kind => [kind.key, kind.name]));
    fill(form.elements.home, data.homes.map(home => [home, label(home)]));
    fillMaps();
    form.elements.size.max = data.total;
    form.elements.gold.max = data.maxGold;
    if (document.activeElement !== $("botLimit")) $("botLimit").value = data.perMap;

    // Rebuilding would drop a click or the keyboard focus.
    if ($("botGroups").contains(document.activeElement)) document.activeElement.blur();
    $("botGroups").replaceChildren(...data.groups.map(groupView));
    $("botNone").hidden = data.groups.length > 0;
  };

  async function load() {
    try {
      data = await api("/api/bots");
      render();
    } catch (error) {
      message(error.message, true);
    }
  }

  form.elements.kind.onchange = () => {
    fillMaps();
    // Crafters have to buy materials before they can sell anything.
    form.elements.gold.value = form.elements.kind.value === "craft" ? 1000 : 100;
  };
  form.onsubmit = event => {
    event.preventDefault();
    const fields = form.elements;
    post({
      action: "create",
      kind: fields.kind.value,
      region: fields.region.value,
      home: fields.home.value,
      size: Number(fields.size.value),
      gold: Number(fields.gold.value),
    });
  };
  $("botLimit").onchange = () => {
    const perMap = Number($("botLimit").value);
    $("botLimit").blur();
    post({action: "limit", perMap});
  };
  $("botStop").onclick = () => post({action: "stopAll"});

  const show = () => { if (location.hash === "#bots") load(); };
  window.addEventListener("hashchange", show);
  setInterval(() => { if ($("auto").checked && !root.hidden) show(); }, 3000);
  show();
})();
