"""Export Java inventory defaults and the shared crafting catalog."""
import json
import re
from pathlib import Path
from math import ceil

root = Path(__file__).resolve().parents[1]

def constant(script, name):
    text = (root / "scripts" / (script + ".gd")).read_text()
    block = text.split("const " + name + " := ", 1)[1]
    end = "}" if block.startswith("{") else "]"
    block = block.split("\n" + end, 1)[0] + end
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", block))

content = {name: constant("town_goods", name) for name in ("STOCK", "SMITH_STOCK", "REFINE", "SAWMILL", "FURNACE", "ESSENCE", "REFINING", "CRAFTING", "SPECIAL", "SMUGGLING")}
content["materials"] = {key: row[0] for key, row in constant("item_catalog", "MATERIALS").items()}
(root / "backend_v2" / "data" / "inventory.json").write_text(json.dumps(content, indent=2) + "\n")

# Tier-one material ratios follow the 2D crafting families (wood, metal, knowledge).
# Keep the six-grade curve below the 28-slot limit even for primordial patterns.
scale = (1, 3, 8, 22, 61, 171)
families = [
    ("Blades", (4, 6, 2), "arming_sword katana scimitar"),
    ("Blades", (4, 8, 2), "longsword"),
    ("Heavy weapons", (3, 7, 2), "mace flail waraxe"),
    ("Heavy weapons", (6, 5, 2), "long_spear trident scythe"),
    ("Bows & staves", (8, 2, 2), "great_bow recurve_bow"),
    ("Bows & staves", (6, 1, 5), "curse_staff loop_staff s_staff"),
    ("Shields", (5, 4, 2), "aspis round_shield kite_shield tower_shield"),
    ("Cloth & leather", (2, 1, 2), "cloth_hood cloth_robe cloth_pants cloth_shoes"),
    ("Cloth & leather", (2, 2, 2), "leather_helmet leather_tunic leather_pants leather_boots"),
    ("Mail & plate", (2, 5, 2), "mail_coif mail_hauberk mail_leggings mail_boots"),
    ("Mail & plate", (2, 7, 3), "plate_helmet plate_chestplate plate_leggings plate_boots"),
    ("Rings", (1, 3, 5), "ashen_oath_ring brookglass_ring embercoil_ring mossbound_ring starling_ring ironroot_ring gilded_moth_ring hollow_moon_ring thornsignet_ring deepdelver_ring"),
    ("Amulets & apparel", (2, 2, 6), "sunward_amulet veilstitch_amulet stormglass_amulet verdant_amulet nullstone_amulet"),
    ("Amulets & apparel", (3, 1, 4), "cape"),
    ("Gathering tools", (3, 5, 1), "pickaxe"),
    ("Gathering tools", (5, 3, 1), "woodcutting_axe"),
]
recipes = {}
grades = [content[k]["outputs"] for k in ("SAWMILL", "FURNACE", "ESSENCE")]
special = {gear: key for key, all_gear in content["SPECIAL"].items() for gear in all_gear}
for group, ratios, keys in families:
    for key in keys.split():
        for tier, factor in enumerate(scale, 1):
            cost = {grade[tier-1]: ratio * factor for grade, ratio in zip(grades, ratios)}
            if key in special:
                cost["primordial_shard" if tier == 6 else special[key]] = 1
            assert sum(ceil(n / 99) for n in cost.values()) <= 28, (key, tier)
            recipes[f"{key}_t{tier}"] = dict(key=key, tier=tier, group=group, cost=cost)
equipment = json.loads((root / "data/equipment.json").read_text())
assert set(special) == {row["key"] for row in recipes.values()} - {"pickaxe", "woodcutting_axe"}
assert set(recipes) == {f"{key}_t{t}" for key in [*equipment, "cape"] if not key.startswith("relic_") for t in range(1,7)}
(root / "data/crafting.json").write_text("{\n" + ",\n".join(
    f'  "{key}": {json.dumps(value)}' for key, value in recipes.items()) + "\n}\n")
