#!/usr/bin/env python3
"""Take the first quest reward from the guide of either city.
Argument: town or desert. Opens one window. Needs a debug build of the server. OUT=folder saves pictures."""
import os, pathlib, shutil, sys, tempfile, time
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
region = (sys.argv[1:] + ["town"])[0]
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    shutil.copytree(BACKEND / "maps", base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools", "data",
                 "player.tscn", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port, log = free_port(), tmp / "client.log"
    env = dict(os.environ, XDG_DATA_HOME=str(tmp / "home"), XDG_CONFIG_HOME=str(tmp / "home"))
    with server(tmp, port, "debug"), process(
            [GODOT, "--resolution", "1280x720", "--path", str(ROOT), "--audio-driver", "Dummy", "--script",
             "tests/test_guide_live.gd", "--", f"--server=ws://127.0.0.1:{port}", f"--region={region}",
             "--temporary-bag"], log, env=env) as client:
        end = time.time() + 100
        while client.poll() is None and time.time() < end:
            time.sleep(.2)
        code = client.poll()
    text = log.read_text()
    print(*[x for x in text.splitlines() if x.startswith(("OK", "GUIDE", "SCRIPT ERROR", "          at"))], sep="\n")
    sys.exit(0 if code == 0 and "GUIDE PASS" in text else 1)
