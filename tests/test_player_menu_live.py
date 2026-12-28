#!/usr/bin/env python3
"""Right-click another player, trade, and chat with windows open, with two real
clients. Opens one window. Needs a release build of the server."""
import json, os, pathlib, shutil, sys, tempfile
from compare_deep_live import BACKEND, ROOT, free_port, process, server

GODOT = os.environ.setdefault("GODOT", str(pathlib.Path.home() / "Downloads/Godot_v4.7.2-stable_linux.x86_64"))
with tempfile.TemporaryDirectory() as folder:
    tmp = pathlib.Path(folder)
    base = tmp / "backend_v2"
    (base / "world-edits").mkdir(parents=True)
    (base / "world-edits/town-npcs.json").write_text(json.dumps(
        [{"id": 118, "key": "service_118", "x": 25.75, "z": 5.75, "height": -0.002, "yaw": 0.0}]))
    shutil.copytree(BACKEND / "maps", base / "maps")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts", "tools",
                 "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port = free_port()
    (tmp / "talk").mkdir()

    def client(hero, *window):
        home = tmp / hero
        return process([GODOT, *window, "--path", str(ROOT), "--audio-driver", "Dummy", "--script",
                        "tests/test_player_menu_live.gd", "--", f"--server=ws://127.0.0.1:{port}", "--region=town",
                        "--temporary-bag", f"--hero={hero}", f"--folder={tmp / 'talk'}", *sys.argv[1:]],
                       tmp / f"{hero}.log", env=dict(os.environ, XDG_DATA_HOME=str(home), XDG_CONFIG_HOME=str(home)))

    code = 1
    with server(tmp, port), client("Guest", "--headless") as guest, client("Host", "--resolution", "1280x720") as host:
        try:
            code = host.wait(timeout=170)
            if "--only=menu" not in sys.argv:
                code = guest.wait(timeout=20) or code
        except Exception as error:
            print(error)
        for name in ["Host", "Guest"]:
            lines = (tmp / f"{name}.log").read_text().splitlines()
            print(name + ":", *[x for x in lines if x.startswith(("OK", "BAD", "HOST", "GUEST", "hero", "FAIL")) or "ERROR" in x or "rror:" in x][:120], sep="\n  ")
    sys.exit(code)
