#!/usr/bin/env python3
"""Merge what the admin panel changed on the server into an update:
  keep_edits.py SHIPPED LIVE UPDATE OUT
SHIPPED has the files as the last update brought them, LIVE as they are on the server,
UPDATE as the new update brings them. Every value changed on the server stays. New and
changed content of the update is added around it. Writes into OUT."""
import json, os, pathlib, sys

FILES = ["data/quests.json", "data/equipment.json", "data/item_rules.json", "backend_v2/data/monster_roster.json",
    "backend_v2/data/monster_drops.json"]
GONE = object()

def merge(base, live, new):
    if live is GONE or base == live:
        return GONE if live is GONE and base is not GONE else new
    if not all(isinstance(value, dict) for value in (live, new)):
        return live
    old = base if isinstance(base, dict) else {}
    found = {key: merge(old.get(key, GONE), live.get(key, GONE), new.get(key, GONE)) for key in {**new, **live}}
    return {key: value for key, value in found.items() if value is not GONE}

if __name__ == "__main__":
    shipped, live, update, out = map(pathlib.Path, sys.argv[1:])
    for file in FILES:
        text = (update / file).read_text()
        if (shipped / file).exists() and (live / file).exists():
            base, mine = (json.loads((folder / file).read_text()) for folder in (shipped, live))
            if base != mine:
                text = json.dumps(merge(base, mine, json.loads(text)), indent=2, ensure_ascii=False) + "\n"
                print(f"Kept the changes made on the server in {file}")
        temp = out / (file + ".tmp")
        temp.write_text(text)
        os.replace(temp, out / file)
