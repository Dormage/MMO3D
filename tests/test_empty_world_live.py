#!/usr/bin/env python3
"""Enter every map of a server without monsters and NPCs, and list whatever the
client still draws. Opens windows. Needs a release build of the server."""
import os, pathlib, shutil, sqlite3, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
MAPS = sys.argv[1:] or ["town", "wetlands", "island", "graveyard", "desert", "ruins2", "pines", "sobioor", "dragon_lair", "cave2"]
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    (base / "world-edits").mkdir(parents=True)
    # All three cities now ship services. Explicit empty layers exercise the
    # server override and ensure the client removes even the baked counters.
    for city in ("town", "desert", "ruins2"):
        (base / "world-edits" / f"{city}-npcs.json").write_text("[]")
    shutil.copytree(BACKEND / "maps", base / "maps")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port = free_port()

    def visit(region):
        log, home, hero = tmp / f"{region}.log", tmp / f"home-{region}", "Empty" + region.replace("_", "")
        env = dict(os.environ, XDG_DATA_HOME=str(home), XDG_CONFIG_HOME=str(home))
        command = [GODOT, "--path", str(ROOT), "--resolution", "640x360", "--audio-driver", "Dummy", "--script",
                   "tests/test_empty_world_live.gd", "--", f"--server=ws://127.0.0.1:{port}", "--region=town",
                   "--temporary-bag", f"--hero={hero}"]
        with process(command, log, env=env) as client:
            for _ in range(600):
                if "READY hero" in log.read_text() or client.poll() is not None:
                    break
                time.sleep(.1)
            with sqlite3.connect(tmp / "players.sqlite", timeout=10) as data:
                data.execute("UPDATE characters SET region=?,x=NULL,z=NULL,height=NULL,end_x=NULL,end_z=NULL,"
                             "end_height=NULL WHERE account_id=(SELECT id FROM accounts WHERE username=? COLLATE NOCASE)", (region, hero))
            try:
                client.wait(timeout=180)
            except subprocess.TimeoutExpired:
                pass  # The log below says how far it got.
            text = log.read_text()
            ok = f"EMPTY {region} strays=0" in text
            return ok, "\n".join(x for x in text.splitlines() if x.startswith(("STRAY", "EMPTY"))) or region + " failed\n" + text[-1500:]

    with server(tmp, port):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(visit, MAPS))
    print("\n".join(text for _, text in results))
    sys.exit(0 if all(ok for ok, _ in results) else 1)
