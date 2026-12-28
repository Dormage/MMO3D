#!/usr/bin/env python3
"""Change a connected player's account type the way the admin panel does.
Needs a release build of the server."""
import os, pathlib, shutil, sqlite3, sys, tempfile, time
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.get("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
os.environ["GODOT"] = GODOT  # The server exports navigation maps with it.
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    base.mkdir()
    shutil.copytree(BACKEND / "maps", base / "maps")
    shutil.copytree(BACKEND / "tests/world-edits", base / "world-edits")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port = free_port()
    log = tmp / "client.log"
    env = dict(os.environ, XDG_DATA_HOME=str(tmp / "home"), XDG_CONFIG_HOME=str(tmp / "home"))
    with server(tmp, port) as api:
        command = [GODOT, "--headless", "--path", str(ROOT), "--audio-driver", "Dummy", "--script",
                   "tests/test_account_type_live.gd", "--", f"--server=ws://127.0.0.1:{port}",
                   "--region=pines", "--temporary-bag", "--gm"]
        with process(command, log, env=env) as client:
            def wait(word):
                for _ in range(600):
                    if word in log.read_text():
                        return
                    if client.poll() is not None:
                        break
                    time.sleep(.1)
                sys.exit(f"No {word}\n" + log.read_text()[-3000:])
            wait("READY hero")
            with sqlite3.connect(tmp / "players.sqlite") as data:
                data.execute("UPDATE characters SET region='pines',x=NULL,z=NULL,height=NULL,end_x=NULL,end_z=NULL,end_height=NULL")
            wait("READY player")
            account = sqlite3.connect(tmp / "players.sqlite").execute(
                "SELECT id FROM accounts WHERE username='SmokeMaster' COLLATE NOCASE").fetchone()[0]
            print(api("api/set-role", {"accountId": account, "role": "gm"})["message"])
            wait("READY gm")
            print(api("api/set-role", {"accountId": account, "role": "player"})["message"])
            wait("READY back")
            wait("HEALTH")
            client.wait(timeout=20)
            print("\n".join(line for line in log.read_text().splitlines() if "HEALTH" in line or "REGION " in line or "ERROR" in line or "PASS" in line))
            sys.exit(client.returncode)
