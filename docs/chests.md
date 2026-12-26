# Treasure chests

Six tiers of chest, hidden around the maps. A player clicks one, the hero walks up, the lid flies open and the loot lands on the ground. The look, the animation, the click and the admin placement work today. **The tier loot rules are not built.** Until they are, every chest drops the default monster loot: 5 gold and one Knowledge Essence.

![All six tiers closed](images/chests/closed.jpg)
![The lids bursting open](images/chests/opening.jpg)
![Open](images/chests/open.jpg)

## Place chests

1. Restart the server on this version. The chest types load at startup.
2. Open the admin panel's world editor and pick a map. "Chest tier 1" to "Chest tier 6" are in the **monster** list of every map, with an active count of 0.
3. Add spawn points for a tier, set its active count and respawn time, and save.

With more spawn points than active chests, the server picks which points are used, and a chest that respawns moves to another free point. That is an easy way to hide one chest among ten possible spots.

Chests are in the monster layer, not the NPC layer, because only monsters have spawn points, active counts, respawn times and drops. Players still see them as NPCs: a name above the chest, no health bar and nothing to fight. The default respawn time of 600 seconds is a placeholder.

The editor has no facing control for monsters. Each chest turns up to about 26 degrees from the camera, based on its position, so its front is always visible and every player sees the same angle.

![Chests in the Wetlands, placed through the admin API](images/chests/in-game.jpg)

## Preview without a server

```bash
godot --path . res://tests/chests.tscn
```

Click a chest or press **1** to **6** to open it. **Space** opens all six, **R** resets them and the wheel zooms.

## What the player sees

| Tier | Chest | At rest | Opening |
| --- | --- | --- | --- |
| 1 | Weathered planks, rusty iron, rope handles | Nothing | 0.5 s, warm light, a few sparks |
| 2 | Oak, bronze and verdigris, emerald | Moving glint | 0.6 s, green light, one shockwave |
| 3 | Navy wood, steel, sapphires | Glint and blue halo | 0.75 s, taller light |
| 4 | Dark violet, silver, grown amethyst, claw feet | Halo, embers, rune ring | 0.9 s, double shockwave, one ribbon of light |
| 5 | Ivory and gold, sun crest, wings, orbiting ring | One spiral, sun sigil | 1.05 s, wings flare, two ribbons, ground tremor |
| 6 | Obsidian dragon with horns, fangs, a slit eye and hovering shards | Two spirals, molten sigil | 1.35 s, triple shockwave, three ribbons, stronger tremor |

The times run from the moment the server opens the chest to the lid bursting open. The colours and the order in which effects appear are those of the weapon tiers in `scripts/weapon_aura.gd`.

- One click opens a chest. There is no inspect step.
- The name shows within 9 m. Chests are not on the minimap, and Tab does not find them.
- Attacks and area skills cannot open a chest. The hero has to walk up to it.
- Loot stays hidden until the lid is up, then arcs out in front of the chest. Pickup is the normal one.
- The open chest stays for about 9 seconds, then folds away.

## Loot rules to build

These are the rules as given. Nothing below is implemented.

1. A chest drops random items of its own tier, from the items that players sold to the black market and that are available as drops.
2. There is a 30% chance of a weapon one tier higher, and a 1% chance of a weapon two tiers higher.
3. A chest can drop at most its allowed tier.
4. If the pool has nothing of the wanted tier, use the closest lower tier that has something.
5. The lowest tier never runs out. It is basic gear, always available and basically useless. At the start, when nothing has been crafted, every chest including tier 6 drops tier 1 weapons.

### What the server is missing

- **Where it goes:** `backend_v2/src/events/handlers/inventory/monster_loot.rs`. The handler already receives the species (`chest_t1` to `chest_t6`), the player and the position. Chests need a branch there, as bosses have.
- **A draw by tier:** `BlackMarket::draw()` picks one random item of any tier. Chests need a draw limited to a tier, and probably to weapons.
- **Several items at once:** `draw()` does not remove the item. It leaves the pool when the drop is saved, so two draws in one opening can return the same item. Draw distinct items, or claim each one before the next draw.
- **Basic gear:** new tier 1 items must be created when the pool is empty. They must not come from the pool.
- **History:** claimed items are recorded as `boss_loot`. Chests should have their own reason.

The client needs no change for this. It shows whatever drops the server creates.

## Open questions

### Tier rolls

1. **What do +1 and +2 mean for tier 5 and 6?** There is no tier 7. A tier 6 chest has no upgrade, and a tier 5 chest has no +2. Options: the roll is wasted, it becomes tier 6, or it gives something else, such as an extra item or more gold.
2. **What is the "allowed tier"?** Rule 3 can mean the chest's own tier, which contradicts rule 2, or the tier after the roll. This report assumes the tier after the roll.
3. **Are 30% and 1% separate?** One roll gives 69% / 30% / 1%. Two rolls give slightly different odds and need a rule for when both succeed.
4. **Is the roll per chest or per item?**
5. **Where does the fallback start after a lucky roll?** If a tier 3 chest rolls tier 4 and there is none, does it try tier 3 next? "Closest tier down" suggests yes.
6. **Do the odds hold when the pool is nearly empty?** One tier 6 item in the pool could go to the first tier 4 chest that hits the 1%.

### What drops

7. **Weapons only, or all gear?** Rule 1 says items, rule 2 says weapons. The pool also holds armour and accessories.
8. **How many items drop, and does the number grow with the tier?** The client places several drops side by side.
9. **Is there gold as well?** Gold decides the winner, so any fixed amount becomes income for bots.
10. **What exactly is basic gear?** It needs a list of items, and a decision on whether it can be sold. If the black market buys it, endless free gear is endless free gold, and it also refills the tier 1 pool.
11. **What happens to a drop nobody picks up?** Drops expire after 90 seconds. A pool item is then gone. Should it go back to the pool?
12. **Can players get back an item they sold themselves?**

### World rules

13. **Who may loot?** As with every monster, only the player who opened the chest can see and take the drops. Should a party share them?
14. **What if two players arrive together?** The server handles requests in order, so the first one in reach gets everything.
15. **How fast do chests respawn, and does the time grow with the tier?** A chest already moves to another point when it has more than one, so camping depends on how many points each tier gets.
16. **Should there be a limit per player or per day?** Bots are allowed and will walk a fixed route between known points. Without a limit, many spare spawn points or guards, chests become the best bot route and are gone before a person finds one.
17. **Is opening a chest instant for everyone?** A short channel that damage interrupts would make guarded chests and PvP around them matter.
18. **Should players hear about a find?** A tier 6 chest could be announced on the map.
19. **Should chests count for quests?** A quest can already name `chest_t1` as a kill target. No quest does.

## What changed on the server

The wire protocol and the database are unchanged.

- `auto_attack_due.rs`: when the target is a chest and the hero is within 1.4 m of its edge, the chest is defeated at once and no swing starts. Loot and respawn then follow the normal monster path.
- `damage_requested.rs`: damage to a chest is ignored.
- `population.rs`: the six species may have an active count of 0, like the town animals. `is_chest()` names them.
- `content/monsters.rs` loads `data/chest_monsters.json`.
- Data rows in `data/combat/monsters.json`, `data/monster_defense.json`, `backend_v2/data/monsters.json` and `backend_v2/data/monster_builds.json`. The server requires a build for every species; the mace listed for chests is never used or dropped.
- Four expected counts in existing tests rose by six, and there is one new test.

## Files

| What | Where |
| --- | --- |
| Models | `assets/models/chests/chest_t1.glb` to `chest_t6.glb` |
| Blender sources | `art/chests/chest_t1.blend` to `chest_t6.blend` |
| Generator for both | `tools/build_chests.py` |
| Opening, effects, loot toss | `scripts/treasure_chest.gd` |
| Shaders | `shaders/chest_*.gdshader` |
| Names, sizes, defaults | `data/chest_monsters.json` |
| Portraits | `assets/ui/portraits/`, `backend_v2/admin/monsters/` |

Rebuild one or more tiers with:

```bash
blender --background --factory-startup --python tools/build_chests.py -- 5 6
```

This overwrites the `.blend` files. After editing one by hand, export it to its GLB yourself and stop using the generator for that tier. Every chest needs the clips `Idle`, `Open` and `Opened`, and the bones `Body`, `Lid` and `Lock`.

## Tests

```bash
godot --headless --path . --script tests/test_chests.gd
```

```bash
godot --headless --path . --fixed-fps 60 --script tests/test_chest_click.gd -- --region=island --temporary-bag
```

```bash
python3 tests/chest_live.py --shots /tmp/chest-shots
```

The last one starts a temporary server, places all six chests through the admin API and opens them with a real client. Build the release server first.
