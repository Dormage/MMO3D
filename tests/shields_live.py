"""Run three Godot clients against a disposable local Rust world. Add --shots for GPU captures."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

from compare_deep_live import BACKEND, ROOT, free_port, process, server

NAMES = ["Amber", "Mica", "Jade"]
# Each pair changes tiers in place. Swap families back inside town.
SCHEDULE = [
    [("aspis", 1), ("round_shield", 2), ("kite_shield", 3)],
    [("aspis", 6), ("round_shield", 5), ("kite_shield", 4)],
    [("round_shield", 1), ("kite_shield", 2), ("tower_shield", 3)],
    [("round_shield", 6), ("kite_shield", 5), ("tower_shield", 4)],
    [("tower_shield", 1), ("aspis", 2), ("round_shield", 3)],
    [("tower_shield", 6), ("aspis", 5), ("round_shield", 4)],
    [("kite_shield", 1), ("tower_shield", 2), ("aspis", 3)],
    [("kite_shield", 6), ("tower_shield", 5), ("aspis", 4)],
]


# One item per slot in helmet, chest, legs, boots order. Each client cycles
# both configurations so every observer sees effects appear and disappear.
ARMOR = [
    [[("cloth_hood", 3), ("plate_chestplate", 6), ("mail_leggings", 5), ("leather_boots", 4)],
     [("plate_helmet", 6), ("mail_hauberk", 3), ("leather_pants", 6), ("cloth_shoes", 2)],
     [("mail_coif", 5), ("leather_tunic", 6), ("cloth_pants", 6), ("plate_boots", 1)]],
    [[("leather_helmet", 6), ("cloth_robe", 6), ("plate_leggings", 3), ("mail_boots", 6)],
     [("cloth_hood", 6), ("leather_tunic", 2), ("mail_leggings", 4), ("plate_boots", 6)],
     [("plate_helmet", 1), ("mail_hauberk", 6), ("leather_pants", 2), ("cloth_shoes", 5)]],
]


def run(tmp, shots, armor=False):
    base = tmp / "backend_v2"
    edits = base / "world-edits"
    edits.mkdir(parents=True)
    (edits / "town-safe.json").write_text(json.dumps({
        "areas": [{"id": 1, "vertices": [[-1, 2], [2, 2], [2, 7], [-1, 7]]}]
    }))
    shutil.copytree(BACKEND / "maps", base / "maps")
    for part in ["project.godot", ".godot", "game.tscn", "map.tscn", "shaders", "scenes", "scripts",
                 "tools", "player.tscn", "data", "assets", "voice_source", "backend_v2/admin", "backend_v2/data"]:
        (tmp / part).symlink_to(ROOT / part)
    assert len({item for row in SCHEDULE for item in row}) == 24
    (tmp / "schedule.json").write_text(json.dumps(SCHEDULE))
    if armor:
        (tmp / "armor.json").write_text(json.dumps(ARMOR))
    port = free_port()
    with server(tmp, port) as api, ExitStack() as stack:
        clients = []
        for i, name in enumerate(NAMES):
            cmd = [os.getenv("GODOT", "godot"), "--path", str(ROOT), "--audio-driver", "Dummy",
                   *(["--windowed", "--resolution", "960x540"] if shots else ["--headless"]),
                   "--max-fps", str([45, 50, 60][i]), "--script", "tests/test_shields_live.gd", "--",
                   f"--server=ws://127.0.0.1:{port}", "--region=town", "--temporary-bag",
                   f"--hero={name}", f"--index={i}", f"--folder={tmp}"]
            env = dict(os.environ, **{f"XDG_{key}_HOME": str(tmp / name / key)
                                      for key in ("DATA", "CONFIG", "CACHE")})
            clients.append(stack.enter_context(process(cmd, tmp / f"{name}.log", env=env)))
        deadline = time.monotonic() + 240
        supplied = False
        while any(client.poll() is None for client in clients):
            if time.monotonic() > deadline or any(c.poll() not in (0, None) for c in clients):
                for name in NAMES:
                    print(name, (tmp / f"{name}.log").read_text()[-900:])
                raise RuntimeError("Client failed or timed out")
            if not supplied and all((tmp / f"id{i}").exists() for i in range(3)):
                for i in range(3):
                    hero = int((tmp / f"id{i}").read_text())
                    pieces = [piece for row in ARMOR for piece in row[i]] if armor else []
                    for key, tier in [("arming_sword", 1), *pieces, *(row[i] for row in SCHEDULE)]:
                        api("api/give-item", dict(characterId=hero, key=key, tier=tier, count=1))
                supplied = True
            time.sleep(.05)
        for name, client in zip(NAMES, clients):
            log = (tmp / f"{name}.log").read_text()
            print(name, *[s for s in log.splitlines() if s.startswith(("SHIELDS","ARMOR"))], sep="\n")
            assert client.returncode == 0 and f"SHIELDS PASS {name}" in log and "ERROR:" not in log, name
            if shots:
                assert len(list(tmp.glob(f"*-{name}.png"))) == (28 if armor else 20), name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", action="store_true")
    parser.add_argument("--armor", action="store_true", help="Swap and verify mixed armor during the shield exercises")
    args = parser.parse_args()
    output = Path(tempfile.mkdtemp(prefix="shields-live-"))
    print("Logs and captures in", output, flush=True)
    with tempfile.TemporaryDirectory(prefix="shields-world-") as folder:
        world = Path(folder)
        try:
            run(world, args.shots, args.armor)
        finally:
            for pattern in ("*.log", "*.png", "schedule.json", "armor.json"):
                for file in world.glob(pattern):
                    shutil.move(file, output / file.name)
