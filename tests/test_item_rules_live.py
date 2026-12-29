#!/usr/bin/env python3
"""Item rules reach a playing client, hold on the server and follow panel edits.
Opens one window. Needs a debug build of the server. OUT=folder saves a picture."""
import json, os, pathlib, shutil, sys, tempfile, time
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    shutil.copytree(BACKEND / "maps", base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    shutil.copytree(ROOT / "data", tmp / "data")  # the panel writes here
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port, log = free_port(), tmp / "client.log"
    env = dict(os.environ, XDG_DATA_HOME=str(tmp / "home"), XDG_CONFIG_HOME=str(tmp / "home"))
    with server(tmp, port, "debug") as fetch, process(
            [GODOT, "--resolution", "1280x720", "--path", str(ROOT), "--audio-driver", "Dummy", "--script",
             "tests/test_item_rules_live.gd", "--", f"--server=ws://127.0.0.1:{port}", "--region=town",
             "--temporary-bag"], log, env=env) as client:
        end, done = time.time() + 80, set()
        while client.poll() is None and time.time() < end:
            for line in log.read_text().splitlines():
                word = line.split(" ")[0]
                if word in done:
                    continue
                if word == "GIVE":
                    print(fetch("api/give-item", dict(characterId=int(line.split()[1]), key="relic_kharoz", tier=6, count=1)))
                elif word == "EDIT":
                    print(fetch("api/item-rules", dict(key="relic_kharoz", no_destroy=True, no_trade=True, no_sell=True)))
                else:
                    continue
                done.add(word)
            time.sleep(.2)
        code = client.poll()
        saved = json.loads((tmp / "data/item_rules.json").read_text())
    text = log.read_text()
    print(*[x for x in text.splitlines() if x.startswith(("OK", "RULES", "SCRIPT ERROR"))], sep="\n")
    assert saved["relic_kharoz"]["no_trade"] and saved["relic_veyl"]["no_destroy"], saved
    sys.exit(0 if code == 0 and "RULES PASS" in text else 1)
