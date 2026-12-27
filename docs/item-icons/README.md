# MMOBPG item icons

[Search the atlas](index.html) · [Definition IDs and file hashes](items.csv) · [Production prompts](prompts.js) · [Pilot record](PILOT.md)

All 82 item keys use distinct 512 × 512 transparent PNGs in [the equipment folder](../../assets/ui/equipment/). Open the atlas locally and select an item to see its art against light or dark backgrounds, its filename and the IDs for each grade. The gallery shows the images before the game adds rarity effects.

The [shared item control](../../scripts/item_icon.gd) and [ground loot](../../shaders/loot_icon.gdshader) use linear mipmap filtering and reserve 4% at each edge for the frame. The existing [art effects](../../shaders/item_effect.gdshaderinc) and [frame effects](../../shaders/item_rim.gdshaderinc) supply tier color, highlights, halo, sparks and state changes. The [web admin](../../backend_v2/src/admin/mod.rs) serves the same files for its gear picker.

## Inventory

| Group | Images | IDs | Contents |
|---|---:|---:|---|
| Weapons | 15 | 90 | Four blades, flail, mace, axe, trident, spear, scythe, three staves and two bows |
| Shields | 4 | 24 | Aspis, round, kite and tower |
| Armor | 17 | 102 | Cloth, leather, mail and plate for head, chest, legs and feet, plus cape |
| Rings | 10 | 60 | One design per named ring |
| Amulets | 5 | 30 | One design per named pendant |
| Tools | 3 | 13 | Tiered pickaxe and woodcutting axe, stackable venom extractor |
| Timber | 7 | 7 | Logs and six lumber grades |
| Metals | 7 | 7 | Ore and six metal grades |
| Knowledge | 7 | 7 | Essence and six refining outputs |
| Components | 7 | 7 | Three weapon parts and four special drops |
| **Total** | **82** | **347** | **82 distinct images** |

The client loads 52 equipment families from [equipment.json](../../data/equipment.json), then adds the cape and 29 materials in [ItemCatalog](../../scripts/item_catalog.gd). Equipment and cape each have six IDs. A material keeps one ID even when looked up at other tiers. The CSV lists each ID once and uses [TownGoods.grade](../../scripts/town_goods.gd) for its usual material grade. Negative IDs are intentional. The Rust [inventory catalog](../../backend_v2/src/content/items.rs) uses the same equipment data, [material IDs](../../backend_v2/data/inventory.json) and cape rule.

This covers items handled by player inventory. The gold coin is a separate 16 × 16 atlas region in [Icons.png](../../assets/ui/rpg/Icons.png), selected in [inventory_panel.gd](../../scripts/inventory_panel.gd). Ability and effect art, T1–T6 frames, portraits and monster attack definitions are separate systems. Gloves are absent from this checkout's catalog and the save migration removes them.

## Updating an icon

1. Keep the existing PNG filename, item key, definition IDs and Godot import UID. The cape and venom extractor now use PNGs. Azure Scale has its own file. Cloth and leather pants have distinct art. The legacy filename spellings for Curse Staff, Embercoil Ring and Deepdelver Ring are intentional. The unused veilthread_knot.png remains outside the item catalog.
2. Keep the full resolution master outside the exported project. Export a transparent square 512 px RGBA PNG with lossless compression and mipmaps. Keep the silhouette legible at 32 px. Leave frames, counts, shadows outside the item and rarity effects out of the image. [The data importer](../../tools/import_equipment.py) checks for client artwork when refreshing definitions and leaves the paintings in place.
3. Update the [brief](art-briefs.csv) and generation record. The built-in image generator produced each painting separately. The prompts list the reference files in order, relative to the masters archive. The first six approved images set the lighting and material style. Densified Wood and Azure Scale use revised silhouettes.
4. Import and audit from the repository root with Godot 4.7.2.

```sh
godot --headless --path . --import
godot --headless --path . --script tools/audit_item_icons.gd
```

[The audit](../../tools/audit_item_icons.gd) checks all 492 item and tier lookups, validates IDs, texture size, alpha, mipmaps and unique artwork, and refreshes the CSV and catalog.js. The 347 IDs include materials once each.

## Preview in the game

Use `./run_game.sh` for normal play. The following offline capture uses a temporary bag. It shows the full collection in live rarity frames followed by a representative 35-slot inventory. Remove `--capture` to save only collection.png and inventory.png.

```sh
godot --path . --windowed --resolution 1600x900 --fixed-fps 30 --disable-vsync --audio-driver Dummy \
  --script tools/preview_item_icons.gd -- --region=island --temporary-bag --capture
cd _runtime/item-icons
ffmpeg -framerate 30 -i frames/%04d.jpg -c:v libx264 -preset fast -crf 15 -pix_fmt yuv420p -movflags +faststart item-collection.mp4
```
