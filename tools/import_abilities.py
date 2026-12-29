"""Refresh local hotbar data and seed missing icons from the sibling MMO client with PyYAML."""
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
# Keep local artwork assignments for abilities with no matching 2D sprite.
book = root / "data/abilities.json"
existing = json.loads(book.read_text()) if book.exists() else {}
actions = {"melee_auto_attack"}
for item in equipment.values():
    if item["slot"] not in ("neck", "ring"):
        for tier in item["tiers"].values():
            actions.update(tier[k] for k in ("attack", "skill") if k in tier)

catalog = {
    "blood_contract": {
        "name": "Blood Contract",
        "duration_ms": 6500,
        "target": "self",
        "description": "An ally must hit Veyl directly before the contract restores his health.",
        "icon": "items_stun.png"
    },
    "sun_seal": {
        "name": "Sun Seal",
        "duration_ms": 6500,
        "target": "self",
        "description": "A different player must strike Kharoz directly before the seal restores him to full health.",
        "icon": "items_stun.png"
    },
    "bone_prison": {
        "name": "Bone Prison",
        "duration_ms": 7000,
        "target": "enemy",
        "description": "Trapped by Ossivar. An ally must strike him directly before the bones close or he recovers all health.",
        "icon": "items_stun.png"
    }
}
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
                    # Never overwrite the high-resolution client artwork.
                    destination = icons / row["icon"]
                    if not destination.exists():
                        shutil.copyfile(path, destination)
                    break
        if "icon" not in row and existing.get(key, {}).get("icon"):
            row["icon"] = existing[key]["icon"]
        catalog[key] = row
# Runtime effect classes in the 2D server override several legacy summaries.
catalog["spear_slow"]["target"] = "enemy"
for key, text in {
    "spear_slow": "Reduces movement speed by 6% for 1.5s.",
    "poison_stack": "Deals damage equal to stacks every second, then loses one stack. Up to 50 per attacker.",
    "shattered_defense": "Reduces defense by 15 for 8s.",
    "tower_wall": "Gain 30 defense for 5s.",
    "tower_bubble": "Absorbs 40 plus twice your defense for 7s. Stacks up to 1000.",
    "wall_slow": "Reduces movement speed by 50% for 5s.",
    "measured_swing": "Every third hit grants Execution Window and deals bonus damage.",
    "execution_window": "Empowers Execute for 2.5s.",
    "reaper_lifesteal": "Heal 10 HP after hitting a surviving target below 50% HP.",
    "burn": "Deals 2 fire damage per stack every second for 5s. Up to 5 stacks per attacker.",
    "curse_dot": "Ticks every 3s for 25s. Up to 50 stacks per caster, plus tier-scaled attack power.",
}.items():
    catalog[key]["description"] = text
for tier in range(1, 7):
    for action, old, new in (
        ("auto_attack_longsword", f"gain {tier} Measured Swing", "gain 1 Measured Swing"),
        ("kindle", "for 4s", "for 5s"),
        ("reaping_edge", "10% of damage dealt", "10 HP"),
        ("flurry", "and gain Flow", "and trigger all your remaining poison ticks. Gain Flow"),
    ):
        row = catalog[f"{action}_t{tier}"]
        row["description"] = row["description"].replace(old, new)

if actions - catalog.keys():
    raise ValueError(actions - catalog.keys())
book.write_text(json.dumps(catalog, indent=2) + "\n")

# Offline combat needs mitigation values, without embedding the server's item builds.
defenses = {}
private = json.loads((root / "backend_v2/data/monster_items.json").read_text())
builds = json.loads((root / "backend_v2/data/monster_builds.json").read_text())
for species, spec in builds.items():
    defense, percent = 10, 100
    for name in spec["build"]["items"]:
        gear = private.get(name)
        if gear is None:
            family, tier = name.rsplit("_t", 1)
            gear = equipment[family]["tiers"][tier]
        defense += gear["stats"].get("defense", 0)
        percent += gear["stats"].get("defense_percent", 0)
    defenses[species] = defense * percent // 100
(root / "data/monster_defense.json").write_text(json.dumps(defenses, indent=2, sort_keys=True) + "\n")
