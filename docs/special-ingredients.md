# Special ingredients

Every piece of gear except the pickaxe and the woodcutting axe needs one ingredient that only monsters and chests drop.

- Tier 1 to 5 gear takes the ingredient of that kind of gear, in the same tier. A tier 3 katana needs a tier 3 Razor Fang.
- Tier 6 gear takes a Primordial Shard from a boss.

[town_goods.gd](../scripts/town_goods.gd) (`SPECIAL`) says which ingredient goes into what. `tools/export_inventory.py` writes the recipes and the server's item list from it.

## Drops

[monster_drops.json](../backend_v2/data/monster_drops.json) holds a table for each monster and chest. The Drops page of the admin panel edits it, and the next kill uses the change. Server updates keep those edits.

| Field | Meaning |
|---|---|
| `gold` | Gold for every looting player, or in the chest |
| `gear` | Chests only: percent chance of a crafted piece from the Black Market's stock |
| `items` | Lines with `item`, `chance` in percent, `min` and `max`. Each one is rolled on its own |
| `tier` | Optional tier of a special ingredient. Without it, it has the tier of the monster, at most 5 |

The item `any_special` is a random special ingredient. A monster without a table gives 5 gold, one essence and has a 15% chance of `any_special`.

## Defaults

`tools/build_drops.py` made the first tables. Each ingredient has one monster per tier that is on a map, chosen to suit it. Monsters on no map are extra sources. The chance per kill of getting a special ingredient is about 30, 24, 18, 14 and 12 percent for tiers 1 to 5, shared between the ingredients of that monster. Do not run the tool again after editing drops, because it replaces the file.
