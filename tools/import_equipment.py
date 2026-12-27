"""Run with Python and PyYAML alongside the MMO checkout."""
import json
from pathlib import Path

import yaml

root = Path(__file__).resolve().parents[1]
source = root.parent / "MMO"
icons = root / "assets/ui/equipment"
catalog = {}
for group in ("weapons", "offhands", "armor", "accessories", "tools"):
    content = yaml.safe_load((source / f"content/{group}.yml").read_text())
    for item in content[group]:
        key = item["key"].removesuffix(f"_t{item['tier']}")
        kind = "accessory" if group == "accessories" else group.removesuffix("s")
        gear = item["gear"][kind]
        icon = item["icon"]
        if icon == "default" and key == "trident":
            icon = "trident.png"
        if key not in catalog:
            # Refresh definitions only. The 3D client owns its painted icon set.
            if not (icons / icon).is_file():
                raise FileNotFoundError(f"Missing 3D item icon for {key}: {icon}")
            catalog[key] = {"icon": icon, "slot": gear["gear_slot"], "tiers": {}}
        row = {"id": item["id"], "name": item["name"],
               "stats": gear.get("stats", gear.get("gathering", {}))}
        # Keep the original gear ID and slot when importing the 2D catalog.
        if key == "leather_helmet":
            row["name"] = row["name"].replace("Leather Helmet", "Leather Hood")
        for action, spec in gear.get("combat", {}).items():
            row[action] = spec["trigger"]
        catalog[key]["tiers"][str(item["tier"])] = row

for key, entry in catalog.items():
    if set(entry["tiers"]) != set("123456"):
        raise ValueError(f"Incomplete tiers for {key}")
(root / "data/equipment.json").write_text(json.dumps(catalog, indent=2) + "\n")
