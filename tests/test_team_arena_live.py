#!/usr/bin/env python3
"""Four players on a throwaway server fight two against two, a party of two
against two who queued alone. Opens one window. Needs a release build of the
server. --watch has six players fight three against three and watches them. --duel runs the older 1v1 queue test instead. OUT=folder saves pictures."""
import os, pathlib, shutil, sys, tempfile
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
script = "tests/test_online_arena_queue.gd" if "--duel" in sys.argv else "tests/test_team_arena_live.gd"
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    # MAPS=folder reuses maps that a server already built
    shutil.copytree(os.environ.get("MAPS", BACKEND / "maps"), base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    # Varric, the arena manager
    (base / "world-edits/town-npcs.json").write_text(
        '[{"id":118,"key":"service_118","x":25.75,"z":5.75,"height":-0.002,"yaw":0.0}]')
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port, log, code = free_port(), tmp / "client.log", 1
    env = dict(os.environ, WATCH="1" if "--watch" in sys.argv else "", XDG_DATA_HOME=str(tmp / "home"), XDG_CONFIG_HOME=str(tmp / "home"))
    with server(tmp, port), process([GODOT, "--resolution", "1280x720", "--path", str(ROOT), "--audio-driver", "Dummy",
                                     "--script", script, "--", f"--server=ws://127.0.0.1:{port}", "--region=town",
                                     "--temporary-bag"], log, env=env) as client:
        try:
            code = client.wait(timeout=110)
        except Exception as error:
            print(error)
    lines = log.read_text().splitlines()
    print(*[x for x in lines if x.startswith(("OK", "TEAM", "QUEUE")) or "ERROR" in x or "   at:" in x][:40], sep="\n")
    sys.exit(code)
