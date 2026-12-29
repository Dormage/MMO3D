/* The Farmed resources page. Dashed lines show the perfect ratio: worked back
   from what all recipes need, and scaled so that the scarcest resource sits
   exactly on its own line. */
(() => {
  const NAMES = {wood: "Wood", ore: "Metal", essence: "Essence"};
  const HEIGHT = 240, PAD = {left: 58, right: 12, top: 12, bottom: 24}, HOUR = 3600000;
  const PLACES = ["bag", "bank", "auction", "ground"];
  const CHARTS = [{key: "farmed", box: $("resFarmed")}, {key: "held", box: $("resHeld")}];
  const picker = $("resWindow");
  const number = n => n > 0 && n < 10 ? String(+n.toFixed(1)) : Math.round(n).toLocaleString();
  const short = n => n >= 10000 ? new Intl.NumberFormat("en", {notation: "compact"}).format(n) : number(n);
  const percent = part => `${part > 0 && part < .1 ? "under 0.1" : +part.toFixed(1)}%`;
  let data = null, asking = 0, pointer = null;

  const stored = localStorage.getItem("resWindow");
  if ([...picker.options].some(option => option.value === stored)) picker.value = stored;

  const make = (name, attributes, text) => {
    const element = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const key in attributes) element.setAttribute(key, attributes[key]);
    if (text !== undefined) element.textContent = text;
    return element;
  };
  const roundTop = max => {
    if (max <= 4) return 4;
    const power = 10 ** Math.floor(Math.log10(max));
    return [1, 2, 4, 6, 8, 10].find(n => n * power >= max) * power;
  };
  const stamp = ms => new Date(ms).toLocaleString([], data.resources[0].farmed_steps.length * data.step_ms > 48 * HOUR
    ? {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"} : {hour: "2-digit", minute: "2-digit"});

  /* What each chart plots: a line per resource and the height of its target. */
  function series(key) {
    const least = Math.min(...data.resources.map(row => row[key] / row.needed));
    return data.resources.map(row => {
      let sum = 0;
      const line = key === "held" ? row.held_steps : row.farmed_steps.map(value => sum += value);
      return {key: row.key, total: row[key], line, target: least * row.needed};
    });
  }

  function draw(chart) {
    const svg = chart.box.querySelector("svg"), width = svg.clientWidth;
    if (!width) return;
    const rows = series(chart.key), total = rows[0].line.length;
    const right = width - PAD.right, bottom = HEIGHT - PAD.bottom;
    const top = roundTop(Math.max(...rows.flatMap(row => [row.target, ...row.line])));
    const x = i => PAD.left + (right - PAD.left) * (i + 1) / total;
    const y = value => bottom - (bottom - PAD.top) * value / top;
    svg.setAttribute("viewBox", `0 0 ${width} ${HEIGHT}`);
    svg.replaceChildren();
    for (const part of [0, .25, .5, .75, 1]) {
      const at = y(top * part);
      svg.append(make("line", {x1: PAD.left, x2: right, y1: at, y2: at, class: part ? "grid" : "axis"}),
        make("text", {x: PAD.left - 8, y: at + 4, "text-anchor": "end"}, short(top * part)));
    }
    const labels = Math.max(2, Math.min(6, Math.floor((right - PAD.left) / 120)));
    for (let n = 0; n < labels; n++) {
      const step = Math.round(total * (n + .5) / labels), at = x(step - 1);
      svg.append(make("line", {x1: at, x2: at, y1: bottom, y2: bottom + 4, class: "axis"}),
        make("text", {x: at, y: HEIGHT - 6, "text-anchor": "middle"}, stamp(data.start_ms + step * data.step_ms)));
    }
    for (const row of rows)
      svg.append(make("line", {x1: PAD.left, x2: right, y1: y(row.target), y2: y(row.target), class: `target ${row.key}`}));
    for (const row of rows) {
      const points = row.line.map((value, i) => value === null ? null : [x(i), y(value)]).filter(Boolean);
      svg.append(make("polyline", {points: points.map(point => point.map(n => n.toFixed(1)).join()).join(" "), class: `line ${row.key}`}));
      if (points.length) svg.append(make("circle", {cx: points.at(-1)[0], cy: points.at(-1)[1], r: 4, class: `dot ${row.key}`}));
    }
    chart.box.querySelector(".resLegend").innerHTML = rows.map(row => {
      const over = row.target ? row.total / row.target - 1 : 0;
      const verdict = !row.target ? "" : over < .005 ? "scarcest" : `${number(over * 100)}% too much`;
      return `<div><i class="${row.key}"></i>${NAMES[row.key]}<b>${number(row.total)}</b>Perfect: ${number(row.target)}${verdict && `<br>${verdict}`}</div>`;
    }).join("");
    const tip = chart.box.querySelector(".netTip");
    tip.hidden = pointer?.chart !== chart;
    if (tip.hidden) return;
    const index = Math.max(0, Math.min(total - 1, Math.round((pointer.x - PAD.left) / (right - PAD.left) * total) - 1));
    const u = x(index);
    svg.append(make("line", {x1: u, x2: u, y1: PAD.top, y2: bottom, class: "cross"}));
    tip.innerHTML = `<small>Until ${esc(stamp(Math.min(data.now_ms, data.start_ms + (index + 1) * data.step_ms)))}</small>` + rows.map(row => {
      const value = row.line[index];
      if (value !== null) svg.append(make("circle", {cx: u, cy: y(value), r: 4, class: `dot ${row.key}`}));
      return `<div><i class="${row.key}"></i>${NAMES[row.key]} <b>${value === null ? "—" : number(value)}</b></div>`;
    }).join("");
    tip.style.left = `${Math.max(0, Math.min(width - tip.offsetWidth, u + (u > width / 2 ? -tip.offsetWidth - 12 : 12)))}px`;
  }

  function tables() {
    const hours = data.counted_ms / HOUR;
    const share = row => hours && row.per_hour ? 100 * row.finished / (row.per_hour * hours) : null;
    const rate = value => hours ? number(value / hours) : "—";
    $("resYield").innerHTML = data.resources.map(row => {
      const part = share(row);
      return `<tr><th scope="row">${NAMES[row.key]}</th><td>${part === null ? "—"
        : `${percent(part)}<meter min="0" max="100" value="${Math.min(100, part)}"></meter>`}</td><td>${rate(row.finished)}</td>
        <td>${number(row.per_hour)}</td><td>${rate(row.spawned)}</td><td>${number(row.count)}</td><td>${rate(row.farmed)}</td></tr>`;
    }).join("");
    $("resPlaces").innerHTML = data.resources.map(row => `<tr><th scope="row">${NAMES[row.key]}</th>${PLACES.map(place =>
      `<td>${number(row.raw[place])}<small>${number(row.refined[place])} refined</small></td>`).join("")}<td>${number(row.held)}</td></tr>`).join("");
    $("resMaps").innerHTML = data.maps.map(map => `<tr><th scope="row">${esc(label(map.region))}</th>${Object.keys(NAMES).map(key => {
      const part = share(map[key]);
      return `<td>${number(map[key].farmed)}${part === null ? "" : `<small>${percent(part)}</small>`}</td>`;
    }).join("")}</tr>`).join("");
    const least = Math.min(...data.resources.map(row => row.needed));
    $("resRatio").textContent = `Dashed lines are the perfect ratio, ${data.resources.map(row =>
      `${(row.needed / least).toFixed(2)} ${NAMES[row.key].toLowerCase()}`).join(" to ")}: what crafting every recipe once takes, counted back through refining. They are set by the scarcest resource. In circulation counts refined pieces as the raw ones they came from (${data.resources[0].pieces.toFixed(1)} pieces from one on average).`;
    const partial = data.since_ms > data.start_ms;
    $("resNote").textContent = partial ? `Counting began ${new Date(data.since_ms).toLocaleString()}; nothing before that is known.` : "";
    $("resNote").hidden = !partial;
  }
  const drawAll = () => { if (data) for (const chart of CHARTS) draw(chart); };

  for (const chart of CHARTS) {
    const svg = chart.box.querySelector("svg");
    svg.setAttribute("height", HEIGHT);
    svg.onpointermove = event => {
      pointer = {chart, x: event.clientX - svg.getBoundingClientRect().left};
      if (data) draw(chart);
    };
    svg.onpointerleave = () => { pointer = null; if (data) draw(chart); };
  }
  new ResizeObserver(drawAll).observe($("resCharts"));

  window.refreshResources = async () => {
    const request = ++asking;
    try {
      const next = await api(`/api/resources?hours=${picker.value}`);
      if (request !== asking) return;
      data = next;
      drawAll();
      tables();
    } catch (error) { message(error.message, true); }
  };
  picker.onchange = () => {
    localStorage.setItem("resWindow", picker.value);
    window.refreshResources();
  };
  setInterval(() => { if ($("auto").checked && location.hash === "#resources") window.refreshResources(); }, 10000);
  if (location.hash === "#resources") window.refreshResources();
})();
