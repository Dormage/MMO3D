# Bringing the 2D client into MMO3D2

## Current build

Open the 28-slot inventory with **I** or **O**. A new offline character starts with an arming sword and 20 bag entries. Drag to move, swap or merge. Select a stack to split it in half. Right-click or double-click to equip or remove an item. Drag a ring to a specific finger. Replace the main hand by swapping in another weapon. A two-handed weapon returns the shield to the bag and requires a spare slot. Drag the portrait to rotate it.

Use **Shift+1–7** on Floating Island or **1–7** elsewhere for owned equipment shortcuts. Shortcut 5 requests the round shield, which requires an eligible main hand. Keys **8–9** and **F8** change regions. **Tab** cycles visible enemies or, when none are in view, friendly players. For unrestricted gear previews, launch with `-- --fitting-room`. This uses a separate temporary session.

### Newbie Guide and Hunter

Click the [Newbie Guide](images/newbie-guide.png) by the market or use **E** or **N** near the closest named character. The Guide keeps the two pages from the 2D introduction, with directions updated for First City. The [Hunter](images/hunter-quest.png) stands by a lantern between the bank and crafting bench. **!** marks an available quest, **?** means you can turn it in, and **…** marks an NPC to talk to for an active objective.

Press **Q** in player view or click **Quests** to see the [quest log](images/quest-log.png). The original quest 4001, *Weapon Frames for the Hunter*, retains the key `wolf_pelts_for_hunter`. Five Straight Guards from your bag earn 25 gold and one Razor Fang. Starter items count. Stored items and items on sale do not. For more guards, visit the Black Market or press **8** to hunt Forest Wolves on Floating Island, collect their drops with **L**, then return with **Tab**.

Version 4 adds quest states to the same offline snapshot. Progress follows bag contents until turn-in. Completion consumes the items and pays the reward once in a single save. The online server keeps its own per-character states in `character_quests`, resolves the fixed quest shapes on the simulation thread, and sends stage views to the client; the client only presents those stages and sends accept, turn-in or talk requests. Author online quests in the loopback dashboard's **Quests** tab: pick NPCs, items, monsters and resources from the server's lists, save, copy the built-in LLM prompt, load returned JSON back into the form, and download the CSV recording sheet. Runtime dialogue is `assets/audio/quests/<quest>/<slot>.ogg`; raw recordings are `voice_source/quests/<quest>/<slot>.wav`. The server never plays or streams audio. Run `godot --headless --script tests/test_quests.gd` for offline transactions and `godot --fixed-fps 60 --script tests/test_town_services.gd -- --temporary-bag --quests-only` for the graphical offline quest flow.

### Inventory and dialogue windows

[Watch the inventory and menu preview](images/inventory.mp4) or view the [inventory](images/inventory.png) and [Black Market](images/black-market.png) screenshots.

The timber frame, recessed leather and parchment surfaces share `scripts/rpg_skin.gd`. The six frames and coin atlas in `assets/ui/rpg` come from the 2D client. Free slots pulse gently, occupied slots react to item changes and the off hand locks when the main hand cannot take a shield. Icon effects progress from plain T1 through a moving highlight, colored halo and high-tier sparks.

Run `tests/dialog_gallery.tscn` with F6. Leave the Black Market to select the crafting bench. Both menus use sample data and never change the inventory. In the game, Drop opens the same window class for confirmation.

Add `RpgDialog` to a CanvasLayer above the HUD. After adding it to the tree, call `present(title, text, options, width)` with the title, text and option dictionaries from the 2D dialogue format. Width is optional. Each option has an id, text and optional disabled flag. Connect `chosen` to receive the original option ID and `dismissed` to handle closing. The keys **1–9** choose by position. Tab and arrow keys move focus, Enter activates and Esc cancels. Drag the title to reposition the window. Opening a dialog blocks manual world input while the simulation continues.

Run `godot --headless --script tests/test_rpg_dialog.gd` to check menu navigation, IDs, disabled choices, scrolling and resizing. Wire live NPC choices to the offline `choose_dialog` stub in the server port when the authoritative dialogue service is available.

### First City trade and crafting

From the [town spawn](images/town-plaza.png), click the Black Market by the blue stall on the left or the Crafting Bench by the workshop on the right. Their nameplates also accept clicks. The character approaches automatically. **E** or **N** opens the nearby service. **Esc** cancels an approach or closes the window.

- [Sell one](images/town-sell.png) spare Razor Fang for 4 gold. [Buy](images/town-buy.png) a Straight Guard for 4 gold. Equipped items stay out of the sell list.
- [Craft](images/town-craft.png) T2 Leather Boots or a T3 Mossbound Ring from starter parts. Refine three Straight Guards into a Longblade Spine. Two spines and three fangs make a T5 cape.

Offers in `scripts/town_goods.gd` are temporary. Each confirmed action affects one item and persists with the offline bag. The online path only requests interactions and transactions via the server port. Server-side menus, price checks, recipe resolution and inventory responses are still pending.

Run `godot --headless --script tests/test_town_trade.gd` for transactions and `godot --fixed-fps 60 --script tests/test_town_services.gd -- --temporary-bag` with a display for the walk-up and menu flow.

### Blacksmith and regional travel

Click the Blacksmith beside the glowing forge on the left of the [plaza](images/town-plaza.png). Choose **Show me your goods** to open the [shop and bag](images/blacksmith.png) or **Browse Auction House** to see player listings. Drag between grids, right-click, double-click or use the selected item's trade button. Confirm to trade one item. Dragging a purchase to a specific slot requires an empty slot or a matching stack.

The 2D shop `starter_blacksmith` in `content/shops.yml` sells a Straight Guard for 50 gold. The other thirty-four offers are offline samples, including the tier 2 Fire Staff and Druid Staff at 20 gold each. Selling uses the same temporary values as the Black Market. A fresh character can sell spare gear to fund a purchase.

Click the [Teleporter](images/teleporter.png) beyond the Crafting Bench. Travel is free. The local menu uses the five playable destinations in `data/regions.json` in place of the old 2D map names. Fairy Brenda waits near each arrival point and returns you to First City. Pick up drops first. The trip preserves the character snapshot, including quests, bank and auction orders, and clears loose drops.

Run `godot --fixed-fps 60 --script tests/test_town_services.gd -- --temporary-bag --smith-only` for the graphical shop flow and `godot --headless --fixed-fps 60 --script tests/test_travel.gd -- --temporary-bag` for all five round trips.

### City Bank

Click the [banker](images/banker.png) below the Black Market in the plaza, or press **E** or **N** nearby. Choose **Open Bank**. The [bank window](images/bank.png) pairs the 28-slot inventory with the original five columns and nine rows from the 2D bank map.

Drag to move, swap or merge stacks in either grid or across grids. Right-click or double-click to send a whole stack to the opposite grid. Split stacks in the inventory first for a partial deposit. Unequip gear before banking it. For gold, type a whole amount or fill it with **All carried** or **All stored**, then press **Deposit gold** or **Withdraw gold**. Esc closes the window.

The offline save retains its original path. Version 1 gains an empty vault and zero bank gold on load. The next accepted transaction saves version 4, including both containers, balances, the auction book and quest states. Bank contents do not count toward equipment, recipes, purchases or sales. The server port has a pending bank request stub for BANK_CITY_1. Run `godot --headless --script tests/test_bank.gd` for migration, invalid transfers, persistence and remote isolation.

### Auction House

Find the [auctioneer](images/auctioneer.png) by the stone pillar above the crafting bench. Click to approach or press **E** or **N** nearby. The [auction window](images/auction-house.png) combines the three original 2D panels in one draggable frame.

- **Listings** shows sample traders. Sell two Razor Fangs for 14 gold from the starter bag, then buy a Straight Guard for 4. Each action opens a quantity and price review before confirmation.
- **My bag** lets you select an item or drag its icon to the order form. **Catalogue** lets you request an item you do not own. Search by name or tier. Equipment trades one instance at a time. Material orders support up to 99 units.
- **My Orders** shows the quantity still open and the unit price. Matching sample orders fill first at their listed prices, best price then oldest order. Unfilled units reserve carried gold or bag items. Cancel to recover the remainder. A full bag can block a cancellation without losing the order.

The 12 sample orders persist in the offline save. Older saves gain them once on migration. No traders run in the background. The sample book changes only through player actions. The server port has pending browse, create, fill and cancellation requests.

Run `godot --headless --script tests/test_auction.gd` for transactions and `godot --fixed-fps 60 --script tests/test_town_services.gd -- --temporary-bag --auction-only` for the graphical flow.

### Loot and persistence

A nearby list opens when you approach a drop. Click a bundle or press **L** for all reachable bundles within three metres. A full bag leaves any bundle that cannot fit on the ground, including its gold. Select a bag item and choose Drop to confirm dropping the whole stack. Ground bundles expire after 90 seconds and disappear on travel or quit. Bag contents, equipped instances and gold survive travel and restart in `user://offline_inventory_v1.dat`. Headless, scripted and `-- --temporary-bag` sessions do not use that save.

The local resolver uses the 2D wolf and goblin material probabilities, a 25% chance of extra T1–T3 gear for ordinary enemies and sample boss bundles. Prismarch grants 45 gold, Prismarch Crystal and a T4 Hollow Moon Ring. Azure Dragon grants 70 gold, Azure Scale and a T5 Stormglass Amulet. Eclipse Seraph grants 120 gold, Seraph's Sunthread and a T6 Sunward Amulet. These are test rewards. Materials stack to 99.

### Authority handoff

The UI sends instance IDs, source and destination slots and expected revisions through `scripts/inventory_client.gd`. The client displays copies of accepted snapshots. The local fixture in `scripts/local_inventory.gd` validates candidate snapshots, saves them before publishing and checks drop range, line of sight, expiration and capacity. Inventory slots are zero-based internally. Translate to the server's slot numbering at the transport boundary.

Search for `TODO(server)` in `scripts/server_port.gd` and `scripts/inventory_client.gd`. The transport contract currently rejects requests. When implementing login, inject the authenticated port at startup and wait for its first inventory snapshot before loading the world. The online path must never load the local fixture. Replace local movement, combat and world interaction decisions with authoritative replies. Ignore late replies from previous regions. Monster rewards must come from world events. Never accept local drop contents, stats or a sandbox save as online input.

Run `godot --headless --script tests/test_inventory.gd` for transactions and isolated save round trips. Run `godot --fixed-fps 60 --script tests/test_inventory_ui.gd -- --region=island --temporary-bag` with a display for pointer events, live preview, drop confirmation and pickup.

The original 15 weapon and four shield GLBs live in `assets/models/weapons`. Run `python3 tools/import_equipment.py` from MMO3D2 with PyYAML and the sibling MMO checkout to refresh the catalog and icons. Reimport in Godot. The common trident uses the icon shared by the other five tiers.

| Content in MMO/content | Designs | Items | Godot presentation |
| --- | ---: | ---: | --- |
| weapons.yml | 15 | 90 | Existing hand-held meshes with tier effects |
| offhands.yml | 4 | 24 | Aspis, round, kite and tower shields |
| armor.yml | 16 | 96 | Cloth, leather, mail and plate across head, body, legs and feet |
| accessories.yml | 15 | 90 | Ten rings across two slots and five necklaces |
| tools.yml | 2 | 12 | Pickaxe and woodcutting axe |
| Local additions | 1 | — | Cape with temporary negative IDs |

The 2D InventoryPanel and EquippedItemsPanel define ten slots including back. The skinned costume carries the body, leg and boot materials. Blender meshes in `assets/models/player/regalia.glb` supply the helmets, shoulders, folded cape, five pendants and ten rings. Green adds shine, blue starts the halo, purple adds sparks, and gold and red add one and two spirals. Run `tests/test_equipment_grip.gd` headlessly to measure both palms during animation.

## Play the local encounter

Press **8** to reach Floating Island. Left-click or right-click a monster to approach and repeat basic attacks. Click the ground, move with WASD, or press Escape to disengage. Right-clicking empty ground without a target still previews a swing. Press **L** within three metres of a drop to collect it. Check the inventory for items and gold.

Press **1** to select the nearest enemy when you have no target. Use **2** for the main hand, **3** for the off hand, **4** for the helmet, **5** for the chest, **6** for the legs and **7** for the boots. You can also click a slot. Hover over skills and effects for details. Completed abilities start a half-second global cooldown alongside their own cooldown. Early inputs are rejected. For a first combo, equip an arming sword, let a basic attack apply Guard Cut and use Rend to convert it to Torn Guard.

[Compare accessory effects at tiers 1 and 6](images/accessories.mp4). This scripted close-up triggers each visual separately. Buy the ten rings and five amulets at the offline Black Market. Capes are in the starter bag and can also be crafted. On Floating Island all accessory effects trigger automatically.

The 2D client loads accessories.yml and skills.yml. Rings provide continuous stats. Hand flashes mark relevant events such as defending, casting, running, hitting or regenerating outside combat. Both slots contribute. The 3D-only cape has animated embroidery that brightens with motion. It adds no combat bonus.

| Necklace | Trigger | Result |
| --- | --- | --- |
| Sunward | Successful cast | Heal for 15–40% of skill power |
| Veilstitch | Successful cast | Gain 15–40% combat speed for two seconds |
| Stormglass | Basic attack | Deal 15–40% extra raw damage |
| Verdant | Successful cast | Gain 15–40% movement speed for two seconds |
| Nullstone | Successful cast | Remove one eligible non-control penalty at any tier |

The two speed effects refresh on a new cast and expire on unequip or defeat. The local player currently has very few debuff sources. Nullstone checks the player's effects and leaves enemy effects intact. Server confirmation of bonuses and removals is pending.

[Watch all 16 armor skills at tiers 1 and 6](images/armor-skills.mp4). The scripted Floating Island preview shows the full set at tier 1, then repeats it at tier 6. The offline Blacksmith stocks an example of each piece. Equip one and use the corresponding hotbar key on Floating Island.

| Key | Slot | Cloth | Leather | Mail | Plate |
| --- | --- | --- | --- | --- | --- |
| **4** | Helmet | Focus | Hunter's Speed | Cleanse | Iron Will |
| **5** | Chest | Time Skip | Vanish | Revenge | Guardian |
| **6** | Legs | Meditate | Life Charge | Patch Up | Bulwark |
| **7** | Boots | Blink | Dash | Run Away | March |

The gestures follow the cast timer. Interrupting Time Skip cancels the gesture before the clock appears. Blink marks both ends of a successful teleport and Dash traces the actual movement path. Both respect existing collision checks. Higher tiers add brighter accents and denser shapes without changing the combat timing.

[Compare the four shield skills at tiers 1 and 6](images/shield-skills.mp4). The preview uses a high-health wolf and scripted hit timing. Buy a shield at the Blacksmith for 22 gold, equip it with a compatible one-handed weapon and use **3** on Floating Island. Timed Block raises the round shield until the next hit or expiry, then flashes gold on a successful block. Tower Wall braces behind a blue barrier. Guarded Advance moves toward the selected enemy with a kite shield. Shield Slam drives the Aspis forward, knocks the enemy back and stuns it. Only the Aspis deals direct shield damage.

`scripts/shield_motion.gd` controls the torso pose, guard duration, recoil and recovery. The holder fits the left palm to the grip after the torso turns. Run `godot --headless --fixed-fps 60 --script tests/test_equipment_grip.gd` to sample all four poses.

[Compare basic shots and both bow skills at tiers 1 and 6](images/bow-skills.mp4). The preview uses a stationary wolf with boosted health. Both bows are in the starter bag. Great Bow's Confident Shot has a braced draw and expanding gold rings. Recurve Bow's Silencing Arrow uses a tilted quick release and contracting violet seal. The projectile in `scripts/bow_arrow.gd` follows the target during flight. The existing combat clock still determines whether the shot hits.

[Watch all ten melee skills at tiers 1 and 6](images/melee-skills.mp4). The preview uses a stationary wolf with boosted health. The Blacksmith carries a sample of each melee weapon. Equip one, select an enemy and press **2** within range.

`scripts/melee_motion.gd` layers skill-specific turns, arm motion and follow-through onto the existing attack clips before wrist alignment. `scripts/melee_impact.gd` creates crossed cuts for Rend, rapid alternating arcs for Flurry, a vertical cleave for Execute, hooked cuts for Gouge, ground fractures for Shatter, a radial burst for Bonk, charge streaks for Blood Rush, three piercing trails for Impale, concentric rings for Lunge and returning energy for Harvest. Tier changes affect the visuals without adding damage events. Blood Rush retains its instant resolution.

[Watch the tier 1 and tier 6 casting comparison](images/elemental-casts.mp4). This in-engine preview holds a wolf still with boosted health and hides the HUD to show each gesture and impact.

Equip the Fire Staff for Kindle and Firebolt. The windup draws the staff back before a forward thrust, followed by a ring of flame and rising sparks. Equip the Druid Staff for Nature Touch and Entangling Roots. The sweeping basic attack applies Chilled and raises ice shards. Use **2** while Chilled is active to plant the staff and bind the enemy in vines. Without Chilled, the same cast applies Chilled first. Frost shares the Druid Staff with nature, as in the 2D rules.

`scripts/cast_motion.gd` samples the staff and upper body together on the existing Cast timeline. The skill projectile leaves 220 ms before impact. `scripts/element_impact.gd` scales the effect by tier and keeps basic attacks smaller. The size of an impact does not change its damage radius.

All 35 active equipment skills have tier-scaled visual effects in the Floating Island encounter. Compare [tier 1 Focus](images/focus-t1.png) with [tier 6 Focus](images/focus-t6.png). Higher tiers add particles, broader arcs, brighter weapon highlights and extra seal details at tiers 3 and 5. [Guardian](images/guardian-t6.png) creates a moving hexagonal shield. [Firebolt](images/firebolt-t6.png) gathers at the staff and travels toward the target during the final 220 ms of the cast.

`scripts/skill_fx.gd` receives windup, interruption, resolution and absorption events from `scripts/gear_skills.gd`. Each status family displays the strongest relevant tier while active. Distinct families can appear together. The visuals have no authority over damage or cooldowns. When the server port lands, feed these events from confirmed cast and status updates.

Run `python3 tools/import_abilities.py` with the same setup as the equipment importer and reimport in Godot to refresh attacks, skills, effects and icons. The local simulation uses preview values for some shields, movement and cooldown modifiers. Enemies only use basic attacks, limiting interactions with interrupts, silence and dispels. Accessory passives are pending. Leaving the island resets local combat effects and cooldowns.

Five Forest Wolves use the scaled wolf boss model. They share the island actors’ local test balance of 60 HP, a 30 m leash and a 15 second respawn. The 2D wolf table supplies a 70% chance of one or two Straight Guards and a 2% chance of one Longblade Spine. Five guaranteed gold per kill, a 90 second pickup lifetime and a three second return to the landing after defeat are preview settings. Staff attacks use skill power. Other basic attacks use attack power. Player defense reduces retaliation damage. Final combat rules and individual enemy builds are pending.

Run the full encounter with `godot --headless --fixed-fps 60 --script tests/test_island_combat.gd -- --region=island`. It covers attack cancellation, ranged damage, melee pursuit, retaliation, loot, repeat collection, monster respawn, player revival, keyboard and mouse activation, cast interruption, cooldowns, damage over time and shield absorption. It also checks that all 210 tiered active skills reach cooldown.

## Inspect Prismarch

Open `tests/prismarch.tscn` and press **F6**. Drag with the left mouse button to orbit and scroll to zoom. Keys **1–6** play Idle, Walk, Run, Attack, Hit and Death in order. The turntable uses the same model and effects as Floating Island. In the game one Prismarch spawns at a random island population point. Its 720 HP, 1.2 second spell warning, single-target damage and crystal reward are local test settings.

The editable source is `art/prismarch/Prismarch.blend`. The rig uses one NLA track per clip. Unhide the rig in the Outliner and solo a track to inspect it. The generator `tools/build_prismarch.py` creates a fresh scene in Blender 5 and writes `assets/models/monsters/prismarch.glb`. Running the generator replaces the exported GLB, so preserve any manual edits separately. Use the NLA Tracks animation export mode. Reimport in Godot to refresh the model and texture. The ground glyph, ribbons, crystal particles and pulse are in `scripts/prismarch.gd` and `shaders/prismarch.gdshader`. They follow clip playback in Godot.

## Inspect Azure Dragon

Run `tests/azure_dragon.tscn` with **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Attack, Hit, Death and Nova. Visit the shrine in Pines to see the full encounter with ground warnings and lightning. Thunder Breath hits a single target one second into Attack. Tempest Break lands 2.2 seconds into Nova and uses the radius sent by the server.

The rig, packed scales and seven NLA tracks are in `art/azure_dragon/AzureDragon.blend`. Unhide the rig and solo a track to inspect it. The generator `tools/build_azure_dragon.py` exports a fresh `assets/models/monsters/azure_dragon.glb` in Blender 5. Preserve manual model edits before regenerating. Keep the Breath and Fan.L/R bones for the mouth and wing emitters. The wing material uses one UV panel per rib with U running from wrist to tip. The attack and storm scripts in `scripts/azure_dragon.gd` and `scripts/azure_storm.gd` sample the animation and combat clocks respectively. The original sprite references are in `../MMO/client/assets/monsters/azure_dragon/animations`.

## Inspect Rimefang

Run `tests/rimefang.tscn` with **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Attack, Hit, Death and Nova. In the Graveyard encounter, **Frost Eruption** plants the raised paw at frame 30 (1 second). **Winter’s Maw** closes the jaw at frame 60 (2 seconds). Both clips have 24 frames of recovery at 30 FPS. The game samples the clips and ice effects from the combat clock, so keep those contact frames fixed when editing the rig.

Open `art/rimefang/Rimefang.blend`, unhide the armature and solo a track in the NLA editor. The generator `tools/build_rimefang.py` exports `assets/models/monsters/rimefang.glb` in Blender 5. Save any manual edits separately before regenerating. Keep the Breath bone as the mist emitter and the Wrist.L and Wrist.R bones for the membranes. Each wing panel uses a separate UV fan with U running from wrist to edge.

Run `godot --headless --fixed-fps 60 --script tests/test_rimefang.gd -- --region=graveyard --temporary-bag` to check navigation, combat, interrupted casts and late joins. The warning circle uses the server’s reach. The two rows of ice fangs follow the marks inside it.

## Inspect Eclipse Seraph

Open `tests/eclipse_seraph.tscn` and press **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Attack, Hit, Death and Nova. Press **E** to preview the second-phase palette. The gallery shows the rig and aura. Visit the shrine in Pines or Flying Islands for the full fight.

**Eclipse Verdict** calls down three blades on a single target. **Crown of Totality** lifts twelve swords around the Seraph. The outside edge of the seal marks the server damage radius, normally 7.53 m. The inner diamonds mark the blade tips. The wings, eclipse and seal change to crimson and violet at half health. Animation frames 48 and 72 respectively land on the server impact tick. Run `godot --headless --fixed-fps 60 --script tests/test_seraph.gd` to check a late join, interruption, both impact poses and their recovery.

The editable source is `art/eclipse_seraph/EclipseSeraph.blend`. Unhide the rig and solo a track in the NLA editor. Running `tools/build_eclipse_seraph.py` from Blender 5 regenerates the GLB and woven textile from scratch. Save hand edits separately before regenerating. Reimport the GLB in Godot. Keep the feather and membrane UVs for `shaders/seraph_wings.gdshader`. The summoned blades, eclipse and ground seal share the combat clock in `scripts/seraph_verdict.gd`.

## Inspect Ossivar, the Hollow King

Open `tests/ossivar.tscn` and press **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Marrow Requiem, Hit, Death and Bone Cathedral. **8** toggles the prison on the practice target. Zoom out to see the entire ward.

The spectral skull leaves the raised hand and reaches the target at frame 50. The two-handed slam hits at frame 69. The client fits these poses to the server's cast window, including accelerated casts below half health. The twelve arches follow the server's area radius, normally 8.55 m. The smaller seal tracks a single victim. When the prison locks, another player can free the captive with a direct hit on Ossivar.

The rig and seven animation tracks are in `art/ossivar/Ossivar.blend`. Unhide the rig to inspect the NLA tracks. Save manual edits separately before running `tools/build_ossivar.py` in Blender 5, which rebuilds the source and GLB. Reimport the GLB and run `godot --headless --fixed-fps 60 --script tests/test_ossivar.gd` to check cast timing, interruptions, missed windups and prison cleanup.

## Inspect Kharoz, the Eclipse King

Open `tests/kharoz.tscn` and press **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Sunfire Verdict, Hit, Death and Eclipse Nova. Press **8** to raise Sun Seal. Press it again to simulate an ally breaking the seal, or wait 6.5 seconds to see it collapse.

Sunfire Verdict leaves the jackal's muzzle and reaches its target at frame 46. Eclipse Nova drops twelve obelisks at frame 60. The server sets the windup for each attack, including the faster casts at half health. The nova warning follows the dunes and stays fixed when Kharoz turns. Its usual radius is 7.68 m. The turquoise eyes on Sun Seal go dark as the rescue window closes.

Maw of Dust slides back, then charges with exponential acceleration. Only his model moves; the actor stays at its server position. `rush()` in `tools/build_desert_fauna.py` and `GROWTH` in `scripts/maw_charge.gd` must use the same curve. Rebuild him with `blender -b --factory-startup -P tools/build_desert_fauna.py -- maw_of_dust` and preview him with `godot --path . res://tests/maw_of_dust_stage.tscn`.

Bilewraith summons two swords for each attack and crosses them to fire a beam. `scripts/summoned_blade.gd` is the reusable sword: give it two colours, then pass a hilt position, directions, `form` (growing) and `melt` (dissolving) every sample. His clip and `scripts/bile_blades.gd` share the `SWING` and `CROSS` times. Rebuild him with `blender -b --factory-startup -P tools/build_bilewraith.py` and preview him with `godot --path . res://tests/bilewraith_stage.tscn`.

Cloudhart rears up while his antlers charge red, then slams them down and pushes out a wall of air. The push is visual only. The antlers use their own `Antler0`-`Antler2` materials, which `scripts/antler_slam.gd` recolours per animal. It shares the `SLAM` time with `hart()` in `tools/build_sky_fauna.py`. Rebuild him with `blender -b --factory-startup -P tools/build_sky_fauna.py -- cloudhart` and preview him with `godot --path . res://tests/cloudhart_stage.tscn`.

Cindermaw has two attack clips. `Attack` is a right punch on the damage tick followed by a left, and `Spin` plays for his skill (`bonk_t5`). The clip only opens the arms: `scripts/cindermaw_brawl.gd` turns the model twice and draws the tornado, so the turn stays smooth at any frame rate. Both files share the `LEFT` and `WHIRL` times. Each attack still deals its damage once. Rebuild him with `blender -b --factory-startup -P tools/build_cindermaw.py` and preview him with `godot --path . res://tests/cindermaw_stage.tscn`.

The three golems share Cindermaw's double punch: `tools/brawl_rig.py` poses it and `scripts/brawler_fx.gd` draws it, so change it there for all four. Their skill (`bonk_t5`) plays the `Smash` clip. `scripts/golem_impact.gd` then draws what it leaves behind on its own clock: a crack that follows the terrain for golem 1, and stones and crystals for golems 2 and 3 (colours in `LOOKS`). Rebuild them with `blender -b --factory-startup -P tools/build_golems.py` and preview them with `godot --path . res://tests/golem_stage.tscn`.

Aurora Ray is a ranged attacker: he carries `great_bow_t3` with Veilbloom's timing, reach and awareness. `scripts/aurora_volley.gd` draws both attacks: five crystal arrows for the basic shot, and a charged ball with a comet tail for `gbow_confident_shot` (the `Charge` clip). The damage tick is when the first arrow or the ball arrives. `SPIT` and `SHOT` are shared with `tools/build_sky_fauna.py`. Preview with `godot --path . res://tests/aurora_ray_stage.tscn`.

Glass Stinger is ranged too, with `great_bow_t2` and the same timing, reach and awareness as Aurora Ray. He attacks from the tip of his tail (`scripts/glass_sting.gd`): a leap that fires one shattering crystal, and the `Charge` clip for `gbow_confident_shot`, which fires an energy bolt. The ball, comet tail and currents live in `scripts/energy_fx.gd` and are shared with Aurora Ray. `FIRE` and `SHOT` are shared with `tools/build_desert_fauna.py`. Preview with `godot --path . res://tests/glass_stinger_stage.tscn`.

The Vampire Countess fights with summoned crystal swords (`scripts/crimson_blades.gd`, `scripts/crystal_sword.gd`): a one-handed cut for the basic attack, with the players' own `weapon_trail.gd` sweep and fading silhouettes, and the `Smash` clip for `harvest`, a two-handed greatsword blow that leaves crystals behind (`scripts/golem_impact.gd`). Both clips move an empty `Blade` joint that the hands follow and the sword is drawn on. `SWING`, `FALL` and `GREAT` are shared with `tools/build_vampire_countess.py`. Preview with `godot --path . res://tests/vampire_countess_stage.tscn`.

Aetherling is a ranged attacker too: `great_bow_t2` with the same timing and reach. His aggro is 0, so he only fights back. `scripts/psychic_howl.gd` draws both attacks from his mouth (the `Jaw` joint). `scripts/psychic_aura.gd` clings to the victim after either hit; after `gbow_confident_shot` it drains into the ground and leaves curling fractals (`scripts/cobra_discharge.gd` with `curl`). `SPIT` and `SHOT` are shared with `tools/build_aetherling.py`. Preview with `godot --path . res://tests/aetherling_stage.tscn`.

Opal Cobra springs to bite (`scripts/cobra_strike.gd`). Her skill, `flurry`, uses the `Charge` clip: light climbs from tail to head along the model's second UV layer (`shaders/body_charge.gdshader`), the hood rattles, and the bite leaves forked lightning on the ground (`scripts/cobra_discharge.gd`). Preview with `godot --path . res://tests/opal_cobra_stage.tscn`.

The other 25 regular monsters share one system. Each has a basic attack (`Attack`) and a stronger one for its skill (`Charge`), and both land in the middle of their clip.

- **Movement:** `tools/monster_moves.py KEY` (or `all`) writes `Attack`, `Charge`, `Walk`, `Run` and `Death` straight into the monster's GLB. It leaves the mesh, `Idle` and `Hit` alone. The poses are in `tools/moves/`, one file per area. The `.blend` files don't contain these clips, so run it again after any `tools/build_*.py` that exports one of these monsters, then reimport.
- **Effects:** `scripts/moves/KEY.gd` draws the two attacks with the shapes in `scripts/fx_kit.gd`. They are visual only.
- **Timing:** `PACE` in `scripts/monster_strike.gd` lists the monsters and how long each takes to recover, which must fit between two attacks. `STRONG` lists the skills that play `Charge`. The movement clips are keyed for the `[.5,1.3]` timing in `scripts/creature_motion.gd`.
- Walking monsters keep their feet planted: `scripts/creature_gait.gd` rebuilds the leg tracks of the walk and run clips from leg length and ground speed, golems get theirs from `march()` in `tools/build_golems.py`, and `PopulationActor` plays both at the real speed. A new walking species needs a row in `creature_gait.gd` `LEGS`, or a measured one in `PACED_STRIDE`. `tests/test_creature_stride.gd` and `tests/test_golem_stride.gd` check for sliding.
- **Sound:** `KEY` and `KEY_charge` in `scripts/monster_attack_audio.gd`.

Preview any of them with `godot --path . res://tests/monster_stage.tscn -- --species=KEY`, adding `--second` for the skill. **N** and **B** switch monster.

The rig and seven animation tracks are in `art/desert_fauna/kharoz.blend`. Unhide the rig to inspect its NLA tracks. Save manual edits separately before running `tools/build_kharoz.py` in Blender 5, which rebuilds the source and GLB. After reimporting, run `godot --headless --fixed-fps 60 --script tests/test_kharoz.gd` to check cast timing, interruptions, missed windups, terrain alignment and both seal outcomes.

## Inspect Veyl, the Debt Collector

Open `tests/veyl.tscn` and press **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Usurer’s Chain, Hit, Death and Shared Tithe. **8** signs a Blood Contract with the practice target. Press it again to simulate an ally voiding the contract, or let the 6.5-second timer run out.

The two wrist chains hit at frame 46. Shared Tithe lands at frame 60 when eight coins stamp the ground. Its usual radius is 7.68 m. The client fits these poses to the server's cast window, including faster casts at half health. The contract chain runs from the pocket watch to the debtor. The hourglasses drain on the server clock. During a live fight another player must land a direct hit on Veyl before the contract expires.

The 30-joint rig and seven animation tracks are in `art/black_market/veyl.blend`. Unhide the rig to inspect its NLA tracks. Save manual edits separately before running `tools/build_veyl.py` in Blender 5, which rebuilds the source and GLB. After reimporting, run `godot --headless --fixed-fps 60 --script tests/test_veyl.gd` for both cast speeds, interruptions, missed windups, coin placement and contract cleanup.

## Inspect Vorrakh, the Sun Eater

Open `tests/vorrakh.tscn` and press **F6**. Drag to orbit and scroll to zoom. Keys **1–7** play Idle, Walk, Run, Solar Maw, Hit, Death and Eclipse Nova. Press **8** to raise Sun Seal. Its jaws close over 6.5 seconds. Press **8** again to simulate an ally breaking the seal.

Solar Maw tracks the vortex in the jaw and hits at frame 46. Eclipse Nova lands at frame 60. The sixteen teeth follow the ground inside the server's attack radius, normally 7.68 m. The single-target Solar Maw has a smaller visual marker. Both animations fit the server's windup and keep 20 frames of recovery. The scorched ground stays where the impact landed.

Unhide the 23-joint rig in `art/vorrakh/Vorrakh.blend` to inspect the seven NLA tracks. Save manual edits separately before rebuilding the source and GLB with `blender -b --factory-startup -P tools/build_vorrakh.py`. After reimporting, run `godot --headless --fixed-fps 60 --script tests/test_vorrakh.gd` to check cast speeds, cancellation, missed windups, terrain alignment and seal cleanup.

## Inspect Vesperion, Keeper of the Last Choir

Open `tests/vesperion.tscn` and press **F6**. Drag to orbit and scroll to zoom. Keys **1–6** play Idle, Walk, Run, Requiem of Glass, Hit and Death. Press **7** for the faster Requiem or **8** to switch between the two idle palettes.

The outer edge of the rose window marks the entire damage area, normally a 6 m radius. The six bells land together on frame 64. Their individual marks are decorative. The server times the downbeat at 2.15 seconds or 1.65 seconds at half health. The final 20 frames let the arms and wrist chimes settle.

Unhide the rig in `art/vesperion/Vesperion.blend` to edit the six NLA tracks. Save manual edits separately before rebuilding with `blender -b --factory-startup -P tools/build_vesperion.py`. After reimporting, run `godot --headless --fixed-fps 60 --script tests/test_vesperion.gd` to check both cast speeds, cancellation, late impacts and terrain alignment. Omit `--headless` to also check the rendered bell transforms.

## Delivery order and acceptance checks

1. **Finish character presentation.** Use the temporary fitting room for unrestricted previews. The cape uses spring-driven motion and a shoulder anchor. Check the hem against stairs and sharp turns, then refine individual footwear silhouettes. Export each family with matching bind poses. Check the boots, shoulder seams, helmet, cape and two ring positions during idle, walk and attack from four views. The current six shield-compatible choices are arming sword, katana, scimitar, mace, flail and waraxe. Validate this assumption before enforcing equipment rules. Longsword retains the 3D two-hand clip while its 2D default uses 1h_slash. Review the support hand through the entire two-hand swing and thrust, string draw and release on both bows, and the procedural staff cast. Author missing skill-specific clips including backslashes and oversized swings. Keep effects aligned with cast and execution times.
2. **Extend the local encounter.** Add stable entity IDs, per-monster balance, enemy casts and shields. Test silence, interrupts, dispels and immunity against those abilities. Implement accessory passives and compare event ordering and combat math against the original game.
3. **Extend inventory integration.** Connect banking to the server and replace the sample Black Market stock with live offers. Replace sample drops, provisional IDs and the local snapshot store when the server is ready. Test replayed and rejected commands across reconnects.
4. **Connect live travel.** Map the original teleporter IDs to the final regional spawns. Validate range and route on the server and wait for its zone change before loading the destination.
5. **Add gathering and crafting.** Place ore and trees from resources.yml with tool requirements. Extend the timber bench workflow to a sawmill, a furnace and a Knowledge Refiner. Each station needs a walkable approach point, interaction highlight and distinct silhouette. Bind stations.yml, refining_recipes.yml and crafting.yml to quantity, ingredient checks, timers, completion and failure. Verify gathering through refining to a crafted item in inventory.
6. **Connect live trading.** Load merchant stock from SHOP_OPEN and wait for confirmed trade results. Connect the auction listings, fills, order creation and cancellation to authoritative updates. Verify simultaneous fills, reconnects and refunds. The Black Market has demand groups in black_market.yml.
7. **Expand creatures and bosses.** Map monsters.yml IDs to the current data/island_monsters.json and data/monsters.json libraries. Check each reused model's license and attribution before distribution. Fill gaps with freely licensed models. Use the Forest Wolf encounter as the behavior template. Custom-model the three Memento Mori bosses Golem2 (Purple Golem), Golem1 and Golem3 with distinct silhouettes, readable windups, hit reactions, death and loot. Test spawn clearance and navigation on slopes and bridges.
8. **Reconnect multiplayer in a later phase.** Mirror GameClientApp login, world snapshots, spawn/despawn, move plans, position corrections, zone updates, combat events, duel requests and responses, inventory and economy updates behind the same client event handlers used by local fixtures. Test reconnect, rejected actions, region changes and remote equipment. Keep authoritative decisions in the existing online game.

## Source map

The Java reference starts at `../MMO/client/src/main/java/com/example/mmo/client/GameClientApp.java`. Its `ui/` package contains panel behavior, visual catalogs, effects, hotbar layout and window position storage. The Godot entry point is `game.tscn`. Input routing lives in `scripts/game_controller.gd`, rig and clips in `scripts/player_controller.gd`, grips in `scripts/weapon_holder.gd`, and equipment in `scripts/equipment_panel.gd`, `scripts/equipment.gd` and `scripts/weapon_aura.gd`.
