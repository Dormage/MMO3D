"use strict";
const site = window.SITE || {};
const $ = id => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
const make = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

// Hero layers drift down at different speeds while the header scrolls away.
if (!calm) {
  const layers = [...document.querySelectorAll(".stage img")];
  let queued = false;
  const drift = () => {
    queued = false;
    const t = Math.min(1, scrollY / $("top").offsetHeight);
    // Shift is a percentage of the scene height, so the smaller duo sprite
    // is measured against the stage, not itself.
    const height = layers[0].parentNode.offsetHeight;
    for (const layer of layers) layer.style.transform = `translateY(${layer.dataset.shift * t * height / 100}px)`;
  };
  addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(drift); } }, { passive: true });
}

// Film: a silent loop until someone presses play.
{
  const loop = $("loop"), player = $("player");
  const saving = navigator.connection && navigator.connection.saveData;
  let started = false;
  if (!calm && !saving && innerWidth > 760) {
    const watch = new IntersectionObserver(([entry]) => {
      if (started) return watch.disconnect();
      if (entry.isIntersecting) {
        if (!loop.src) loop.src = "assets/film-loop.mp4";
        loop.play().catch(() => {});
      } else loop.pause();
    }, { threshold: .25 });
    watch.observe(player);
  }
  $("play").onclick = () => {
    started = true;
    loop.pause();
    let film;
    if (site.youtubeId) {
      film = make("iframe", { title: "MMOBPG film", allow: "autoplay; encrypted-media; fullscreen", allowFullscreen: true,
        src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(site.youtubeId)}?autoplay=1` });
    } else {
      // The 1080p master is 174 MB. Phones and data savers get the 37 MB cut.
      const small = saving || Math.min(screen.width, screen.height) < 700;
      film = make("video", { controls: true, playsInline: true, poster: "assets/film-poster.webp", src: `assets/film-${small ? 720 : 1080}.mp4` },
        make("track", { kind: "captions", srclang: "en", label: "English", src: "assets/film.vtt" }));
    }
    player.replaceChildren(film);
    film.focus();
    if (film.play) film.play().catch(() => {});
  };
}

// World map
{
  const places = [
    ["town", "Greenmarch", 484, 1620, "Where everyone starts. Bank, forge, auction house, and a beekeeper with a problem."],
    ["island", "Flying Islands", 356, 260, "Meadows above the clouds, guarded by the Azure Dragon and Prismarch."],
    ["pines", "Riverpine", 428, 880, "Forest roads and river crossings between Greenmarch and the wider world."],
    ["wetlands", "The Hollow Mire", 1368, 1588, "Lantern-lit bridges over dark water. Ossivar, the Hollow King, is home."],
    ["sobioor", "Sobioor", 1408, 348, "Lava rivers and jackal statues. Vorrakh, the Sun Eater, waits past the gate."],
    ["desert", "Ashkari Bazaar", 2184, 392, "A walled market in the sand. Kharoz, the Eclipse King, rules outside it."],
    ["graveyard", "Palegrave", 2152, 888, "Poison lakes, crooked trees, and Rimefang asleep among the headstones."],
    ["ruins2", "Tollhaven", 1296, 988, "Everyone here pays a toll. Veyl, the Debt Collector, makes sure of it."],
    ["cave2", "The Lantern Deep", 2144, 1500, "Glowing caves under the mire. Follow the light to Orivane, if you must."],
    ["dragon_lair", "Black Dragon Lair", 2928, 688, "No road leads here. Bring friends."]
  ];
  const map = $("map"), card = $("place");
  const show = place => {
    const [id, name, , , text] = place;
    card.querySelector("img").src = `assets/region-${id}.webp`;
    card.querySelector("img").alt = `${name}, in the game`;
    card.querySelector("h3").textContent = name;
    card.querySelector("p").textContent = text;
    for (const pin of map.querySelectorAll("button")) pin.setAttribute("aria-pressed", pin.dataset.id === id);
  };
  for (const place of places) {
    const [id, name, x, y] = place;
    const pin = make("button", { type: "button", onclick: () => show(place) },
      make("i", { className: "coin" }, make("img", { src: `assets/pin-${id}.svg`, alt: name, width: 100, height: 120 })), make("span", { textContent: name, ariaHidden: "true" }));
    // Uneven delays keep the pins from moving in step.
    pin.style.setProperty("--wait", `${-map.children.length * 1.7 % 6}s`);
    pin.dataset.id = id;
    pin.style.left = `${x / 32}%`;
    pin.style.top = `${y / 20}%`;
    map.append(pin);
  }
  show(places[0]);
}

// Crafting costs, from data/crafting.json (arming sword, tiers 1 to 6)
[12, 36, 96, 264, 732, 2053].forEach((n, i, all) => {
  const bar = make("i");
  bar.style.width = `${n / all[5] * 100}%`;
  $("cost").append(make("div", {}, make("span", { textContent: `Tier ${i + 1}` }), bar, make("b", { textContent: n.toLocaleString("en") })));
});

// Bosses: a silent loop of the one you pick, and its full clip on request.
// To add one, run boss-clip.sh for its files and add a line here.
{
  const bosses = [
    ["kharoz", "Kharoz, the Eclipse King", "Ashkari Bazaar", "He rules the sand outside the bazaar and brings his own sunset.", "Sunfire Verdict, Eclipse Nova"],
    ["azure_dragon", "Azure Dragon", "Flying Islands", "The meadow is lovely. The weather is personal.", "Thunder Breath, Tempest Break"],
    ["prismarch", "Prismarch", "Flying Islands", "Part mountain, part jewellery, no sense of humour about either.", "Prism Break, Faultline Crown"],
    ["ossivar", "Ossivar, the Hollow King", "The Hollow Mire", "All crown and bones, and still convinced the swamp is a kingdom.", "Marrow Requiem, Cathedral of Bones"],
    ["rimefang", "Rimefang", "Palegrave", "Asleep among the headstones, until you walk past.", "Frost Eruption, Winter’s Maw"],
    ["veyl", "Veyl, the Debt Collector", "Tollhaven", "You owe Veyl. You just don’t remember signing.", "Usurer’s Chain, Shared Tithe"],
    ["vorrakh", "Vorrakh, the Sun Eater", "Sobioor", "It has already eaten one sun, and it is still hungry.", "Solar Maw, Eclipse Nova"],
    ["orivane", "Orivane, the Lantern Sovereign", "The Lantern Deep", "The prettiest light in the caves has jaws.", "Gilded Shear, Lantern Corona"],
    ["black_dragon", "The Black Dragon", "Black Dragon Lair", "It does not fight alone. Neither should you.", "Call the Brood, Cataclysm"]
  ];
  const video = $("boss-video"), full = $("boss-full"), roster = $("roster");
  const saving = navigator.connection && navigator.connection.saveData;
  const loops = !calm && !saving;
  let current, whole = false, visible = false;
  // Nothing is fetched until the section is on screen.
  const play = () => {
    if (!visible || !(whole || loops)) return video.pause();
    const src = `assets/boss-${current}-${whole ? "full" : "loop"}.mp4`;
    if (video.getAttribute("src") !== src) video.src = src;
    video.play().catch(() => {});
  };
  const mode = value => {
    whole = value;
    video.muted = video.loop = !whole;
    video.controls = whole;
    full.textContent = !whole ? "Watch the full clip" : loops ? "Back to the short loop" : "Close the clip";
    if (!whole) { video.removeAttribute("src"); video.load(); }
    play();
  };
  const show = ([id, name, place, text, moves]) => {
    current = id;
    video.poster = `assets/boss-${id}.webp`;
    video.setAttribute("aria-label", `${name}, in the game`);
    $("boss-name").textContent = name;
    $("boss-text").textContent = text;
    $("boss-moves").replaceChildren(make("b", { textContent: "Known for: " }), moves);
    for (const button of roster.children) button.setAttribute("aria-pressed", button.dataset.id === id);
    mode(false);
  };
  for (const boss of bosses) {
    const button = make("button", { type: "button", onclick: () => show(boss) },
      make("img", { src: `assets/boss-${boss[0]}.webp`, alt: "", loading: "lazy", width: 1280, height: 720 }),
      make("span", {}, make("b", { textContent: boss[1] }), make("small", { textContent: boss[2] })));
    button.dataset.id = boss[0];
    roster.append(button);
  }
  show(bosses[0]);
  full.onclick = () => mode(!whole);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    // A clip someone paused stays paused when they scroll back.
    if (!visible) video.pause();
    else if (!whole) play();
  }, { threshold: .25 }).observe(video);
}

// Live leaderboard. Names come from players, so they are only ever set as text.
{
  const status = $("status"), table = $("table"), offline = $("offline"), body = table.tBodies[0];
  const boards = {
    gold: { columns: ["Gold"], cells: row => [row.gold.toLocaleString("en")], empty: "Nobody has any gold yet" },
    arena: { columns: ["Rating", "Won", "Lost", "Drawn"], cells: row => [row.rating, row.wins, row.losses, row.draws], empty: "No ranked duels yet" }
  };
  let board = "gold", latest, timer;
  const draw = () => {
    for (const id in boards) $(`by-${id}`).setAttribute("aria-pressed", id === board);
    if (!latest) return;
    const { columns, cells, empty } = boards[board], ranking = latest[board];
    table.tHead.rows[0].replaceChildren(...["Rank", "Player", ...columns].map(name => make("th", { scope: "col", textContent: name })));
    body.replaceChildren(...ranking.map((row, i) => {
      const rank = make("td");
      if (i < 3) rank.append(make("img", { src: `assets/rank-${i + 1}.webp`, alt: String(i + 1), width: 256, height: 256 }));
      else rank.textContent = i + 1;
      return make("tr", {}, rank, ...[row.name, ...cells(row)].map(v => make("td", { textContent: v })));
    }));
    table.hidden = !ranking.length;
    offline.hidden = !!ranking.length;
    if (!ranking.length) {
      offline.querySelector("h3").textContent = empty;
      $("why").textContent = "The server is awake. First place is anyone’s.";
    }
  };
  for (const id in boards) $(`by-${id}`).onclick = () => { board = id; draw(); };
  const load = async () => {
    clearTimeout(timer);
    try {
      const reply = await fetch(site.leaderboardUrl, { cache: "no-store", signal: AbortSignal.timeout(8000) });
      if (!reply.ok) throw new Error(reply.status);
      const data = await reply.json();
      if (!Array.isArray(data.gold)) throw new Error("unexpected reply");
      latest = data;
      $("by-arena").parentNode.hidden = !Array.isArray(data.arena);
      if (!Array.isArray(data.arena)) board = "gold";
      draw();
      status.textContent = Number.isInteger(data.online) ? `Live, ${data.online} ${data.online === 1 ? "player" : "players"} online` : "Live";
    } catch {
      status.textContent = latest ? "Connection lost, showing the last known ranking" : "";
    }
    if (!document.hidden) timer = setTimeout(load, (site.leaderboardSeconds || 10) * 1000);
  };
  if (site.leaderboardUrl) {
    load();
    document.addEventListener("visibilitychange", () => document.hidden ? clearTimeout(timer) : load());
  }
}

// Downloads
{
  const agent = navigator.userAgent;
  const labels = [];
  const yours = /Android|iPhone|iPad/.test(agent) ? "" : /Windows/.test(agent) ? "windows" : /Mac/.test(agent) ? "macos" : /Linux/.test(agent) ? "linux" : "";
  for (const [id, name] of [["windows", "Windows"], ["linux", "Linux"], ["macos", "macOS"]]) {
    const { url, size } = (site.downloads || {})[id] || {};
    const button = url ? make("a", { className: "btn", href: url, textContent: "Download" })
      : make("span", { className: "btn", textContent: "Coming soon" });
    if (url) button.setAttribute("aria-label", `Download for ${name}`);
    else button.setAttribute("aria-disabled", "true");
    const label = make("p", {});
    const show = version => { label.textContent = [id === yours && "Looks like your system", url && version, url && size].filter(Boolean).join(", "); };
    show("");
    labels.push(show);
    $("cards").append(make("div", { className: id === yours ? "card yours" : "card" },
      make("h3", { textContent: name }), label, button));
  }
  // The released version, from the feed that installed games update from.
  fetch("downloads/updates/latest.json", { cache: "no-cache" }).then(reply => reply.json())
    .then(feed => { for (const show of labels) show(`Version ${JSON.parse(feed.latest).build}`); }).catch(() => {});
}

// Questions
for (const [question, answer] of [
  ["How do I win?", "Have the most gold."],
  ["Can I play without a bot?", "Yes. It is a proper game, and playing it yourself is the best way to learn what is worth automating."],
  ["Is using a bot cheating?", "No. Bots are allowed, and we expect you to find a way to improve your chances with one."],
  ["When does it start?", site.dates || "Dates will be announced here."],
  ["Who can join?", site.eligibility || "It is made for computer science students. Details will be announced here."],
  ["What can I win?", site.prizes]
]) if (answer) $("faq").append(make("dt", { textContent: question }), make("dd", { textContent: answer }));
