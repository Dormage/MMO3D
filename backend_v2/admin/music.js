/* The Music page. Songs move by dragging or with the arrows. Nothing reaches
   the players before Save. */
(() => {
  const box = $("musicMaps"), saveButton = $("musicSave"), undo = $("musicUndo");
  let saved = null, regions = {}, dragged = null, asking = false;

  // Most songs have two recordings: "Name(1)" and "Name".
  const songName = song => {
    const name = song.split("/").pop();
    if (name.endsWith("(1)")) return `${name.slice(0, -3)} · take 1`;
    return saved.songs.includes(`${song}(1)`) ? `${name} · take 2` : name;
  };
  const list = map => regions[map] ??= [];
  const has = (map, song) => list(map).some(entry => entry.song === song);
  const state = value => JSON.stringify(saved.maps.map(map => value[map] ?? []));
  const changed = () => saved && state(regions) !== state(saved.regions);

  function take(data) {
    saved = data;
    regions = structuredClone(data.regions);
    draw();
  }

  /* Move a song to a place on the same or another map. */
  function move(from, index, to, place) {
    const entry = list(from)[index];
    if (from !== to && has(to, entry.song)) {
      message(`${songName(entry.song)} is already on ${mapName(to)}.`, true);
      return;
    }
    list(from).splice(index, 1);
    if (from === to && place > index) place--;
    list(to).splice(place, 0, entry);
    draw();
  }

  function row(map, entry, index) {
    const name = esc(songName(entry.song)), last = list(map).length - 1;
    const item = document.createElement("li");
    item.draggable = true;
    item.className = entry.active ? "" : "off";
    item.innerHTML = `<label title="Play this song here"><input type="checkbox" ${entry.active ? "checked" : ""}><span>${name}</span></label>
      <button data-do="up" aria-label="Move ${name} up" ${index ? "" : "disabled"}>↑</button>
      <button data-do="down" aria-label="Move ${name} down" ${index < last ? "" : "disabled"}>↓</button>
      <button data-do="remove" aria-label="Remove ${name} from this map">×</button>`;
    item.querySelector("input").onchange = event => { entry.active = event.target.checked; draw(); };
    item.onclick = event => {
      const act = event.target.dataset.do;
      if (act === "up") move(map, index, map, index - 1);
      if (act === "down") move(map, index, map, index + 2);
      if (act === "remove") { list(map).splice(index, 1); draw(); }
    };
    item.ondragstart = event => {
      dragged = {map, index};
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", songName(entry.song));
    };
    item.ondragend = () => { dragged = null; unmark(); };
    return item;
  }

  const unmark = () => box.querySelectorAll(".drop, .dropEnd").forEach(e => e.classList.remove("drop", "dropEnd"));
  /* The place in the list under the mouse. */
  const placeAt = (songs, y) => {
    const place = [...songs.children].findIndex(item => {
      const area = item.getBoundingClientRect();
      return y < area.top + area.height / 2;
    });
    return place < 0 ? songs.children.length : place;
  };

  function draw() {
    box.replaceChildren(...saved.maps.map(map => {
      const card = document.createElement("section");
      card.className = "musicMap";
      const playing = list(map).filter(entry => entry.active).length;
      const free = saved.songs.filter(song => !has(map, song));
      card.innerHTML = `<h3>${esc(mapName(map))}</h3><p>${playing ? `${playing} of ${list(map).length} songs play` : "No music"}</p><ol></ol>
        <select aria-label="Add a song to ${esc(mapName(map))}" ${free.length ? "" : "disabled"}><option value="">Add a song…</option>${free.map(song => `<option value="${esc(song)}">${esc(songName(song))}</option>`).join("")}</select>`;
      const songs = card.querySelector("ol");
      songs.append(...list(map).map((entry, index) => row(map, entry, index)));
      card.querySelector("select").onchange = event => { list(map).push({song: event.target.value, active: true}); draw(); };
      card.ondragover = event => {
        if (!dragged) return;
        event.preventDefault();
        unmark();
        const place = placeAt(songs, event.clientY);
        if (songs.children[place]) songs.children[place].classList.add("drop");
        else songs.classList.add("dropEnd");
      };
      card.ondrop = event => {
        if (!dragged) return;
        event.preventDefault();
        const from = dragged;
        dragged = null;
        move(from.map, from.index, map, placeAt(songs, event.clientY));
        unmark();
      };
      return card;
    }));
    saveButton.disabled = undo.disabled = !changed();
    $("musicNote").textContent = changed() ? "You have changes that are not saved." : "";
  }

  window.refreshMusic = async () => {
    if (asking || changed()) return;
    asking = true;
    try { take(await api("/api/music")); } catch (error) { message(error.message, true); }
    asking = false;
  };
  undo.onclick = async () => {
    regions = structuredClone(saved.regions);
    await window.refreshMusic();
  };
  saveButton.onclick = async () => {
    saveButton.disabled = true;
    try {
      take(await api("/api/music/save", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({revision: saved.revision, regions})}));
      message("Music saved");
    } catch (error) { message(error.message, true); draw(); }
  };
  addEventListener("beforeunload", event => { if (changed()) event.preventDefault(); });
  if (location.hash === "#music") window.refreshMusic();
})();
