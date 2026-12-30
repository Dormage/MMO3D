# Treasure chests

Six tiers of chest, hidden around the maps. A player clicks one, the hero walks up, the lid flies open and a loot window opens next to the player's bag. Admins place chests in the world editor.

![All six tiers closed](images/chests/closed.jpg)
![The lids bursting open](images/chests/opening.jpg)
![Open](images/chests/open.jpg)

## Place chests

1. Restart the server on this version. The chest types load at startup.
2. Open the admin panel's world editor, pick a map and the **Resources** layer, and choose "Treasure chests · All tiers".
3. Add spawn points, by hand or with a polygon. All six tiers share them.
4. Set how many chests of each tier are out at a time and their cooldown, and save. The counts are for the whole map.

There must be at least as many points as active chests of all tiers together. With more points, the server picks which are used, and a chest that respawns moves to another free point, where a chest of another tier may have been before. That is an easy way to hide one chest among ten possible spots.

In `<map>-resources.json` the points are the `chest` list, and `chest_t1` to `chest_t6` are in `settings`. Files with a list for each tier still load: the points are joined.

The server spawns chests like monsters. Players still see them as NPCs: a name above the chest, no health bar and nothing to fight. The default respawn time of 600 seconds is a placeholder.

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
- Once the lid is up, the loot window opens. It looks and works like the trade window: "Collect all", drag to a bag slot, double-click or right-click. Escape closes it, and so does walking away.
- Clicking an open chest again shows what is left. No timer is shown anywhere, and the server does not send one.

## Loot rules

| Rule | How it works |
| --- | --- |
| Contents | One crafted item, 5 gold, one Knowledge Essence and a 10% chance of a random special ingredient of the chest's tier (tier 6: two chances for tier 5) |
| Crafted item | From the black market's stock, with its ID and maker. The best tier in stock up to the chest's tier, random within that tier. No upgrades |
| Nothing suitable in stock | Everything but the crafted item |
| Who may loot | Everyone in reach. The contents are shared and the first to take an item gets it |
| Despawn | One minute after the **first** opening. Closing or reopening does not change it |
| Emptied | Despawns at once |
| Left inside | Deleted for good. It does not return to the black market |
| Respawn | The normal respawn time, counted from the despawn |

The item leaves the black market when the chest opens. If the server stops while a chest is open, its contents are lost.

### Other drops

- Monsters drop gold, one Knowledge Essence and sometimes a [special ingredient](special-ingredients.md).
- The Drops page of the admin panel changes what every monster and chest gives, and how often.
- Bosses drop their gold and one **Primordial Shard**. They no longer draw from the black market. Tier 6 gear, except tools, costs one shard instead of the three old boss materials.
- Monster and boss drops are deleted after 30 seconds. Gathered materials and items a player dropped keep 90 seconds.

### Death

A player who dies loses everything worn, everything in the bag, and their own items still lying on the ground.

- Killed by a player: a random half stays at the body, and only the killer can see and take it, for one minute. The rest is destroyed. A stack counts as one item. With an odd number, the last item goes either way.
- Killed by a monster: everything is destroyed. The last hit decides who made the kill.
- Safe: gold, the bank, auction orders and the quest's venom extractor.
- Game masters lose nothing. The role belongs to the account and is set on the character's sheet on the dashboard's Players page. It applies at once.
- Safe deaths: arena matches, survival runs and duels both players agreed to.
- The weapon is lost too. Without one, a player fights with bare hands until they find or buy another.

## Server events

`backend_v2/src/events/chest.rs` defines them, with one handler file each in `events/handlers/chest/`.

| Event | Effect |
| --- | --- |
| `open` | Fills the chest the first time, schedules `despawn` 6,000 ticks later, and sends the contents |
| `take`, `take_all` | Checks reach and bag revision, saves the bag, then removes the items from the chest |
| `changed` | Sends the new contents to everyone looking, or starts `despawn` when the chest is empty |
| `close` | Stops sending updates to that player |
| `despawn` | Destroys the leftovers and defeats the chest, so the population schedules the next one |

Every step is in the item history: `chest_opened`, then `chest_loot` or `chest_expired`. An item can only be taken if its last entry is `chest_opened`, so a destroyed one cannot come back. Items lost in a death are recorded as `death`; looted ones then as `player_kill` with the new owner.

**Wire protocol:** inventory requests 21 (`chest_take`), 22 (`chest_take_all`) and 23 (`chest_close`), and the new message `0x8216` with the contents. Server and client must be updated together.

## Chests as monsters

- `auto_attack_due.rs`: when the target is a chest and the hero is within 1.4 m of its edge, the chest opens and no swing starts.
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
| Opening and effects | `scripts/treasure_chest.gd` |
| Loot window | `scripts/chest_window.gd` |
| Loot rules | `backend_v2/src/events/handlers/chest/` |
| Monster drops, death | `monster_loot.rs` and `death_penalty.rs` in `backend_v2/src/events/handlers/inventory/` |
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

The last one starts a temporary server, places all six chests through the admin API and loots them with a real client, including one that is left to despawn. It takes about two minutes. Build the release server first, and leave the mouse alone when using `--shots`.

```bash
cargo test --manifest-path backend_v2/Cargo.toml chest
```
