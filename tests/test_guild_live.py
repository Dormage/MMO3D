#!/usr/bin/env python3
"""Three players on a throwaway server found, fill and disband a guild. Opens
one window. Needs a release build of the server. OUT=folder saves pictures."""
import os, pathlib, shutil, sqlite3, sys, tempfile, time
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    # MAPS=folder reuses maps that a server already built
    shutil.copytree(os.environ.get("MAPS", BACKEND / "maps"), base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    # The banker
    (base / "world-edits/town-npcs.json").write_text(
        '[{"id":103,"key":"service_103","x":25.75,"z":5.75,"height":-0.002,"yaw":0.0}]')
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port, log, code = free_port(), tmp / "client.log", 1
    env = dict(os.environ, XDG_DATA_HOME=str(tmp / "home"), XDG_CONFIG_HOME=str(tmp / "home"))
    with server(tmp, port) as fetch, process(
            [GODOT, "--resolution", "1280x720", "--path", str(ROOT), "--audio-driver", "Dummy",
             "--script", "tests/test_guild_live.gd", "--", f"--server=ws://127.0.0.1:{port}", "--region=town",
             "--temporary-bag"], log, env=env) as client:
        end, paid = time.time() + 110, False
        while client.poll() is None and time.time() < end:
            text = log.read_text()
            if "SCRIPT ERROR" in text:
                break
            for line in text.splitlines():
                if line.startswith("GOLD ") and not paid:
                    paid = True
                    fetch("api/give-item", {"characterId": int(line.split()[1]), "key": "arming_sword", "tier": 1, "count": 1})
                    print("gold", fetch("api/give-gold", {"characterId": int(line.split()[1]), "amount": 100})["message"])
            time.sleep(.2)
        code = client.poll() if client.poll() is not None else 1
    lines = log.read_text().splitlines()
    print(*[x for x in lines if x.startswith(("OK", "GUILD")) or "ERROR" in x or "   at:" in x or "WARN" in x][:40], sep="\n")
    with sqlite3.connect(tmp / "players.sqlite") as db:
        left = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in
                ["guilds", "guild_members", "guild_items", "guild_invites", "mail"]}
    print("left in the database:", left)
    sys.exit(code or int(any(left.values())))
