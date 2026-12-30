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

The item `any_special` is a random special ingredient. A monster without a table gives 5 gold, one essence and has a 0.5% chance of `any_special`.

## Defaults

`tools/build_drops.py` made the first tables.

- Every monster drops two ingredients of its own tier. The chance for each is 0.5, 0.4, 0.3, 0.2 and 0.1 percent for tiers 1 to 5.
- An ingredient that no placed monster of its tier drops is a rare find on a monster one tier stronger, at a tenth of its normal chance. For tier 5 those are the bosses Veyl, Azure Dragon and Orivane, at 0.1 percent, and the dragon whelps at 0.01 percent.
- Animals drop no ingredients.
- A chest has a 10% chance of a random ingredient of its tier. A tier 6 chest has two such chances for tier 5.

Do not run the tool again after editing drops, because it replaces the file.
