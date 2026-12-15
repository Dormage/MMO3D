"""Refresh local hotbar data and icons from the sibling MMO client with PyYAML."""
import json
import re
import shutil
from pathlib import Path

import yaml

root = Path(__file__).resolve().parents[1]
source = root.parent / "MMO"
icons = root / "assets/ui/abilities"
icons.mkdir(exist_ok=True)
equipment = json.loads((root / "data/equipment.json").read_text())
actions = {"melee_auto_attack"}
for item in equipment.values():
    if item["slot"] not in ("neck", "ring"):
        for tier in item["tiers"].values():
            actions.update(tier[k] for k in ("attack", "skill") if k in tier)

catalog = {}
for group in ("attacks", "skills", "effects"):
    entries = yaml.safe_load((source / f"content/{group}.yml").read_text())[group]
    for entry in entries:
        key = entry["id"]
        if group != "effects" and key not in actions:
            continue
        if group == "effects" and (not entry.get("duration_ms") and key not in ("bonk_stun", "measured_swing")):
            continue
        fields = ("name", "duration_ms", "target", "tick_interval_ms") if group == "effects" else (
            "name", "trigger_range", "resolve_range", "cooldown_ms", "cast_time_ms",
            "execution_time_ms", "base_power", "skill_power_multiplier", "attack_power_multiplier")
        row = {field: entry[field] for field in fields if field in entry}
        text = entry.get("description", entry.get("summary", ""))
        row["description"] = re.sub(r"\[\[.*?\|(.*?)\]\]", r"\1", text)
        if entry.get("icon"):
            for folder in (("items", "skills") if group == "effects" else ("skills", "items")):
                path = source / "client/assets" / folder / "icons" / entry["icon"]
                if path.is_file():
                    row["icon"] = folder + "_" + path.name
                    shutil.copyfile(path, icons / row["icon"])
                    break
        catalog[key] = row
if actions - catalog.keys():
    raise ValueError(actions - catalog.keys())
(root / "data/abilities.json").write_text(json.dumps(catalog, indent=2) + "\n")
