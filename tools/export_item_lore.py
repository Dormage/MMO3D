"""Copy display-only item text and action references from the original content."""
import json
import re
import sys
from pathlib import Path
import yaml

root = Path(__file__).resolve().parents[1]
content = Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/"MMO/content"
equipment = json.loads((root/"data/equipment.json").read_text())
abilities = json.loads((root/"data/abilities.json").read_text())
lore = {}
references = {}
templates = {}
for group in ("items","weapons","tools","accessories","armor","offhands","attacks","skills","effects"):
    for row in yaml.safe_load((content/(group+".yml")).read_text())[group]:
        if group in ("attacks","skills","effects"):
            description = row.get("description",row.get("summary",""))
            if row["id"] in abilities and "[[" in description:
                templates[row["id"]] = description
            effects = re.findall(r"\[\[(?:effect|skill):([\w-]+)\|", row.get("description",""))
            ids = [key for key in dict.fromkeys(effects) if key in abilities]
            if ids and row["id"] in abilities:
                references[row["id"]] = ids
        elif row.get("flavor_text") and (row["key"].rsplit("_t",1)[0] in equipment or
                group=="items" and (2100<=row["id"]<2310 or row["id"] in (2001,2002,2003))):
            lore[row["key"]] = row["flavor_text"]
(root/"data/item_lore.json").write_text(json.dumps(dict(lore=lore,effects=references,templates=templates),indent=2,ensure_ascii=False)+"\n")
