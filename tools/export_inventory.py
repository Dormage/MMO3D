"""Refresh trusted Java defaults when offline sample content changes."""
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]

def constant(script, name):
    text = (root / "scripts" / (script + ".gd")).read_text()
    block = text.split("const " + name + " := ", 1)[1]
    end = "}" if block.startswith("{") else "]"
    block = block.split("\n" + end, 1)[0] + end
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", block))

content = {name: constant("town_goods", name) for name in ("STOCK", "SMITH_STOCK", "REFINE", "RECIPES", "SAWMILL", "FURNACE", "ESSENCE", "REFINING")}
content["starter"] = constant("local_inventory", "START")
content["materials"] = {key: row[0] for key, row in constant("item_catalog", "MATERIALS").items()}
(root / "server" / "inventory.json").write_text(json.dumps(content, indent=2) + "\n")
