"""Walk out of a temporary safe zone and back with a second Godot client watching."""
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from compare_deep_live import BACKEND, ROOT, free_port, process, server

godot = os.environ.get("GODOT", "godot")
with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    base = tmp / "backend_v2"
    edits = base / "world-edits"
    edits.mkdir(parents=True)
    (edits / "town-safe.json").write_text(json.dumps({
        "areas": [{"id": 1, "vertices": [[-1, 2], [2, 2], [2, 7], [-1, 7]]}]
    }))
    shutil.copytree(os.environ.get("STANCE_MAPS", BACKEND / "maps"), base / "maps")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts",
                 "tools", "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    port = free_port()

    def client(name):
        home = str(tmp / name)
        return process([godot, "--headless", "--path", str(ROOT), "--script", "tests/test_back_carry_live.gd",
                        "--", f"--server=ws://127.0.0.1:{port}", "--region=town", "--temporary-bag",
                        f"--hero={name}", f"--folder={tmp}"], tmp / f"{name}.log",
                       env=dict(os.environ, XDG_DATA_HOME=home, XDG_CONFIG_HOME=home, XDG_CACHE_HOME=home))

    with server(tmp, port) as api, client("Walker") as walker, client("Watcher") as watcher:
        for _ in range(600):
            if (tmp / "ready").exists() or walker.poll() is not None:
                break
            time.sleep(.05)
        if (tmp / "ready").exists():
            hero = int((tmp / "ready").read_text())
            for key in ["trident", "round_shield"]:
                api("api/give-item", dict(characterId=hero, key=key, tier=5, count=1))
        passed = True
        for name, child in [("Walker", walker), ("Watcher", watcher)]:
            code = child.wait(timeout=55)
            log = (tmp / f"{name}.log").read_text()
            print(name, *[s for s in log.splitlines() if s.startswith(("START ", "STANCE", "ERROR", "SCRIPT ERROR"))], sep="\n")
            passed &= code == 0 and "STANCE PASS" in log and "ERROR:" not in log
        raise SystemExit(0 if passed else 1)
