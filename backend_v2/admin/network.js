/* Activity charts on the Network page. The server keeps an hour of traffic per
   second, so a window is complete even right after opening the page. */
(() => {
  const SIDES = [["in", "Incoming", "#8ebee6"], ["out", "Outgoing", "#dda95a"]];
  const HEIGHT = 190, PAD = {left: 58, right: 12, top: 12, bottom: 24};
  const count = n => n >= 100 ? Math.round(n).toLocaleString() : String(+n.toFixed(1));
  const CHARTS = [
    {key: "messages", box: $("netMessages"), format: n => `${count(n)}/s`, base: 10},
    {key: "bytes", box: $("netBytes"), format: n => `${netBytes(+n.toFixed(n < 1024 ? 0 : 1))}/s`, base: 1024},
  ];
  const picker = $("netWindow");
  let data = null, asking = 0, pointer = null;

  const stored = localStorage.getItem("netWindow");
  if ([...picker.options].some(option => option.value === stored)) picker.value = stored;

  const make = (name, attributes, text) => {
    const element = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const key in attributes) element.setAttribute(key, attributes[key]);
    if (text !== undefined) element.textContent = text;
    return element;
  };
  /* A round scale: 1, 2 or 5 times a power of ten, or of two for bytes. */
  function roundTop(max, base) {
    if (max <= 4) return 4;
    if (base === 1024) return 2 ** Math.ceil(Math.log2(max));
    const power = 10 ** Math.floor(Math.log10(max));
    return [1, 2, 4, 10].find(n => n * power >= max) * power;
  }
  const clock = (ms, seconds) => new Date(ms).toLocaleTimeString([], seconds
    ? {hour: "2-digit", minute: "2-digit", second: "2-digit"} : {hour: "2-digit", minute: "2-digit"});

  function draw(chart) {
    const rows = data[chart.key], total = rows.in.length, step = data.step * 1000;
    const svg = chart.box.querySelector("svg"), width = svg.clientWidth;
    if (!width) return;
    const right = width - PAD.right, bottom = HEIGHT - PAD.bottom;
    const top = roundTop(Math.max(0, ...rows.in, ...rows.out), chart.base);
    /* Every value is the rate of the step that ends at its x position. */
    const x = i => PAD.left + (right - PAD.left) * (i + 1) / total;
    const y = value => bottom - (bottom - PAD.top) * value / top;
    svg.setAttribute("viewBox", `0 0 ${width} ${HEIGHT}`);
    svg.replaceChildren();
    for (const part of [0, .5, 1]) {
      const at = y(top * part);
      svg.append(make("line", {x1: PAD.left, x2: right, y1: at, y2: at, class: part ? "grid" : "axis"}),
        make("text", {x: PAD.left - 8, y: at + 4, "text-anchor": "end"}, chart.format(top * part).replace(".0 ", " ")));
    }
    /* Time labels stay on round times and travel left with the data. */
    const wanted = data.seconds * 1000 / Math.max(2, Math.floor((right - PAD.left) / 110));
    const every = [10, 15, 30, 60, 120, 300, 600, 900, 1800].map(s => s * 1000).find(ms => ms >= wanted) || 1800000;
    const end = data.start_ms + total * step;
    for (let at = Math.ceil(data.start_ms / every) * every; at <= end; at += every) {
      const u = x((at - data.start_ms) / step - 1);
      svg.append(make("line", {x1: u, x2: u, y1: bottom, y2: bottom + 4, class: "axis"}));
      if (u > PAD.left + 24 && u < right - 24)
        svg.append(make("text", {x: u, y: HEIGHT - 6, "text-anchor": "middle"}, clock(at, every < 60000)));
    }
    for (const [side, , color] of SIDES) {
      const first = rows[side].findIndex(value => value !== null);
      if (first < 0) continue;
      const points = rows[side].slice(first).map((value, i) => `${x(i + first).toFixed(1)},${y(value).toFixed(1)}`);
      svg.append(make("polyline", {points: points.join(" "), stroke: color, class: "line"}));
    }
    const tip = chart.box.querySelector(".netTip");
    const hovering = pointer?.chart === chart;
    const index = hovering
      ? Math.max(0, Math.min(total - 1, Math.round((pointer.x - PAD.left) / (right - PAD.left) * total) - 1)) : total - 1;
    for (const [side] of SIDES) {
      const now = rows[side][total - 1];
      chart.box.querySelector(`[data-side=${side}] b`).textContent = now === null ? "—" : chart.format(now);
    }
    tip.hidden = !hovering;
    if (!hovering) return;
    const u = x(index);
    svg.append(make("line", {x1: u, x2: u, y1: PAD.top, y2: bottom, class: "cross"}));
    const lines = SIDES.map(([side, name, color]) => {
      const value = rows[side][index];
      if (value !== null) svg.append(make("circle", {cx: u, cy: y(value), r: 4, fill: color, class: "dot"}));
      return `<div><i class="${side}"></i>${name} <b>${value === null ? "—" : chart.format(value)}</b></div>`;
    });
    const upTo = data.start_ms + (index + 1) * step;
    tip.innerHTML = `<small>${esc(clock(upTo - step, true))}${data.step > 1 ? ` – ${esc(clock(upTo, true))}, average` : ""}</small>${lines.join("")}`;
    tip.style.left = `${Math.max(0, Math.min(width - tip.offsetWidth, u + (u > width / 2 ? -tip.offsetWidth - 12 : 12)))}px`;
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
    chart.box.querySelector(".netLegend").innerHTML = SIDES.map(([side, name]) =>
      `<span data-side="${side}"><i class="${side}"></i>${name} <b>—</b></span>`).join("");
  }
  new ResizeObserver(drawAll).observe($("netCharts"));

  window.refreshNetworkCharts = async () => {
    const request = ++asking;
    const next = await api(`/api/network/history?seconds=${picker.value}`);
    /* A slow answer for another window must not replace the chosen one. */
    if (request !== asking) return;
    data = next;
    drawAll();
  };
  picker.onchange = () => {
    localStorage.setItem("netWindow", picker.value);
    window.refreshNetworkCharts().catch(error => message(error.message, true));
  };
  if (location.hash === "#network") refreshNetwork();
})();
