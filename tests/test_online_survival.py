#!/usr/bin/env python3
"""One survival run on a throwaway server. Opens one window. Needs a release build
of the server. OUT=folder saves pictures, CLOSE=click or escape picks how to leave."""
import os, pathlib, shutil, subprocess, sys, tempfile
from compare_deep_live import BACKEND, ROOT, free_port, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    shutil.copytree(BACKEND / "maps", base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    # The arena manager
    (base / "world-edits/town-npcs.json").write_text(
        '[{"id":118,"key":"service_118","x":24.25,"z":6.75,"height":-0.002,"yaw":0.0}]')
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port = free_port()
    env = dict(os.environ, XDG_DATA_HOME=str(tmp / "home"), XDG_CONFIG_HOME=str(tmp / "home"))
    with server(tmp, port):
        done = subprocess.run(
            [GODOT, "--resolution", "1280x720", "--path", str(ROOT), "--audio-driver", "Dummy",
             "--script", "tests/test_online_survival.gd", "--", f"--server=ws://127.0.0.1:{port}", "--region=town",
             "--temporary-bag"], env=env, capture_output=True, text=True, timeout=150)
    lines = (done.stdout + done.stderr).splitlines()
    print(*[x for x in lines if x.isupper() or "ERROR" in x or "   at:" in x or x.startswith(("RESULT", "FAIL", "OK"))
            or "urvival" in x][:40], *lines[-3:], sep="\n")
    sys.exit(done.returncode)
