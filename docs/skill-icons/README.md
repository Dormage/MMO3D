# MMOBPG skill and status icons

The [client artwork](../../assets/ui/abilities/) uses 512 × 512 transparent PNGs. The [ability catalog](../../data/abilities.json) maps tiers to a shared icon and assigns related symbols to effects without dedicated art. The filenames keep their original spelling for compatibility. Empty gear slots retain their labels.

Godot imports the icons with mipmaps. The combat HUD, item inspector and rich text tooltips use linear filtering. The HUD still draws cooldowns, hotkeys, timers and stack counts separately.

After importing in Godot, run `godot --headless --path . --script tools/audit_ability_icons.gd` to check catalog coverage, inline skill and effect references, duplicate or unused images, transparency, dimensions and mipmaps. The legacy [2D importer](../../tools/import_abilities.py) preserves existing client images. Review any newly seeded sprites before release.

## Art direction

Built-in image generation used each corresponding 2D icon as a reference and requested transparent output. The shared prompt below was followed by the subject in each row. Final PNGs were sized for the same resolution as the inventory art.

> Redraw the small attached pixel-art sprite as a polished modern hand-painted 3D fantasy MMORPG ability icon. Use it as a loose palette and concept reference, replace all pixels with fresh smooth dimensional illustration. One very clear bold graphic silhouette and exaggerated action readable at 24–60 px. Chunky sculpted shapes with controlled bevel highlights, deep colored occlusion and crisp rim lighting, rich saturated jewel colors, intense luminous accents, elegant directional brush strokes. Minimal effects, a few tapered streaks or bright sparks only where they clarify the action. Center the complete subject inside the square, longest dimension about 87% of the canvas with clear transparent padding all around. ONE square icon 1024x1024 on true transparent alpha. No typography, letters, numerals, logos, frames, decorative border, badge, circle behind the symbol, backdrop, scenery, black square, checkerboard, pixelation or sticker outlines.

| File | Subject |
|---|---|
| [skills_bleeding_cut.png](../../assets/ui/abilities/skills_bleeding_cut.png) | Bleeding Cut. A broad gleaming curved silver scimitar blade cutting diagonally up-right, cropped to just its sweeping tip and a small part of a bronze guard, a bold arc of bright red magical energy follows its right edge with two tiny red drops. Cold blue steel contrasts against scarlet. |
| [skills_blink.png](../../assets/ui/abilities/skills_blink.png) | Blink. Luminous green teleport trail incl diagonal flash between two green stars. |
| [skills_blood_rush.png](../../assets/ui/abilities/skills_blood_rush.png) | Blood Rush. A blood red waraxe sweeping down-right with hot red motion. |
| [skills_bonk.png](../../assets/ui/abilities/skills_bonk.png) | Bonk. Heavy silver blue mace impact with dazed stars and dark red shock burst. |
| [skills_bulwark.png](../../assets/ui/abilities/skills_bulwark.png) | Bulwark. Warm peach gold shield with central white upward chevron and brace. |
| [skills_cleanse.png](../../assets/ui/abilities/skills_cleanse.png) | Cleanse. A big mint four-point star with small sparkles of purification. |
| [skills_confident_shot.png](../../assets/ui/abilities/skills_confident_shot.png) | Confident Shot. Strong golden arrow blazing upper right with two warm orange streaks. |
| [skills_crusking_chain.png](../../assets/ui/abilities/skills_crusking_chain.png) | Crushing Chain. Fiery orange flail head and arcing gold chain. |
| [skills_curse.png](../../assets/ui/abilities/skills_curse.png) | Curse. Menacing purple skull black sockets violet aura. |
| [skills_dash.png](../../assets/ui/abilities/skills_dash.png) | Dash. Brown leather boot running with green speed lines. |
| [skills_disrupting_shot.png](../../assets/ui/abilities/skills_disrupting_shot.png) | Disrupting Shot. Black purple arrow piercing violet star with orange rays. |
| [skills_dstaff_entangling_roots.png](../../assets/ui/abilities/skills_dstaff_entangling_roots.png) | Entangling Roots. Emerald thorned curling vines wrapping ankle. |
| [skills_execute.png](../../assets/ui/abilities/skills_execute.png) | Execute. Vertical orange-red glowing heavy sword lifted point up. |
| [skills_firebolt.png](../../assets/ui/abilities/skills_firebolt.png) | Firebolt. Yellow-orange flaming meteor hurtling toward lower right. |
| [skills_flurry.png](../../assets/ui/abilities/skills_flurry.png) | Flurry. Three rapid lime green curved sword slashes. |
| [skills_focus.png](../../assets/ui/abilities/skills_focus.png) | Focus. Golden meditating figure radiant chest star. |
| [skills_gouge.png](../../assets/ui/abilities/skills_gouge.png) | Gouge. A red jagged slash from blade. |
| [skills_guard_cut.png](../../assets/ui/abilities/skills_guard_cut.png) | Guard Cut. Orange-red shield with diagonal slash. |
| [skills_guardian.png](../../assets/ui/abilities/skills_guardian.png) | Guardian. Winged cyan and white radiant shield. |
| [skills_harvest.png](../../assets/ui/abilities/skills_harvest.png) | Harvest. Blood-pink glowing skull with reaper crescent. |
| [skills_hauberk_revenge.png](../../assets/ui/abilities/skills_hauberk_revenge.png) | Revenge. Spiky mail breastplate pink-red recoil flash. |
| [skills_heavy_chop.png](../../assets/ui/abilities/skills_heavy_chop.png) | Heavy Chop. Steel axe slamming down-left yellow impact flash. |
| [skills_hunter_speed.png](../../assets/ui/abilities/skills_hunter_speed.png) | Hunter's Speed. Three mint turquoise crescent speed trails shaped like a hawk wing. |
| [skills_impale.png](../../assets/ui/abilities/skills_impale.png) | Impale. Icy cyan spearhead hunting diagonal up-right. |
| [skills_iron_will.png](../../assets/ui/abilities/skills_iron_will.png) | Iron Will. Steel greathelm visor with cross. |
| [skills_kindle.png](../../assets/ui/abilities/skills_kindle.png) | Kindle. Looping orange and gold flame curling around a glowing ember. |
| [skills_kite_advance.png](../../assets/ui/abilities/skills_kite_advance.png) | Guarded Advance. Dark blue kite shield in motion. |
| [skills_life_charge.png](../../assets/ui/abilities/skills_life_charge.png) | Life Charge. Green magic surge with health glow. |
| [skills_life_fracture.png](../../assets/ui/abilities/skills_life_fracture.png) | Life Fracture. Fractured dark purple heart split by diagonal white lightning. |
| [skills_lunge.png](../../assets/ui/abilities/skills_lunge.png) | Lunge. Blade moving lower right with peach speed rays. |
| [skills_march.png](../../assets/ui/abilities/skills_march.png) | March. Silver plate boot in motion. |
| [skills_measured_swing.png](../../assets/ui/abilities/skills_measured_swing.png) | Measured Swing. Sword surrounded by a golden sweeping arc. |
| [skills_meditate.png](../../assets/ui/abilities/skills_meditate.png) | Meditate. Green white hourglass green flow. |
| [skills_nature_touch.png](../../assets/ui/abilities/skills_nature_touch.png) | Nature Touch. Bright blue nature staff glint with leaves. |
| [skills_patch_up.png](../../assets/ui/abilities/skills_patch_up.png) | Patch Up. Emerald green shield gold healing plus. |
| [skills_percise_thrust.png](../../assets/ui/abilities/skills_percise_thrust.png) | Precise Thrust. A single bold spear with a long pointed silver blade angled upper right and fitted with a gold collar. One tiny orange four-point glint on the blade. Crisp clean cutout without any haze or glow behind it. Leave 7% margin. |
| [skills_poisoned_cut.png](../../assets/ui/abilities/skills_poisoned_cut.png) | The second pass used the first illustration with this prompt. Make a clean single fantasy skill icon cutout from this illustration. Retain the detailed painted weapon, rich colors and action. Remove ALL foggy white background haze, leaving only solid hard edged illustration and vivid colorful streaks suspended on TRANSPARENT pixels. No broad outer glow of any kind. Ensure 7% margin of transparent pixels around every edge. Square composition. Poisoned Cut. Curved silver scimitar blade cutting diagonally up-right with green venom drops. |
| [skills_rattle.png](../../assets/ui/abilities/skills_rattle.png) | Rattle. Dazed silver skull with small orange concussion waves. |
| [skills_reaping_edge.png](../../assets/ui/abilities/skills_reaping_edge.png) | Reaping Edge. Crimson hook-shaped scythe blade. |
| [skills_rend.png](../../assets/ui/abilities/skills_rend.png) | Rend. Orange sword ripping through red shield. |
| [skills_run_away.png](../../assets/ui/abilities/skills_run_away.png) | Run Away. Light brown boot running red flare. |
| [skills_shatter.png](../../assets/ui/abilities/skills_shatter.png) | Shatter. Broken amber round shield. |
| [skills_shield_slam.png](../../assets/ui/abilities/skills_shield_slam.png) | Shield Slam. Solid round bronze spiked shield impact. |
| [skills_silencing_arrow.png](../../assets/ui/abilities/skills_silencing_arrow.png) | Silencing Arrow. Violet arrowhead crossing silenced mask. |
| [skills_stealth.png](../../assets/ui/abilities/skills_stealth.png) | Stealth. Misty white hooded shade. |
| [skills_time_skip.png](../../assets/ui/abilities/skills_time_skip.png) | Time Skip. Purple swirling clock. |
| [skills_timed_block.png](../../assets/ui/abilities/skills_timed_block.png) | Timed Block. Crimson gold round shield with precise star reflection. |
| [skills_tower_wall.png](../../assets/ui/abilities/skills_tower_wall.png) | Tower Wall. Upright pale steel tower shield. |
| [skills_trained_shot.png](../../assets/ui/abilities/skills_trained_shot.png) | Trained Shot. Gold arrow with three stars. |
| [skills_triple_jab.png](../../assets/ui/abilities/skills_triple_jab.png) | Triple Jab. Three sharp blue spear thrusts up right. |
| [skills_vanish.png](../../assets/ui/abilities/skills_vanish.png) | Vanish. Swirling silver mist vortex. |
| [items_atk_speed_up.png](../../assets/ui/abilities/items_atk_speed_up.png) | Attack Speed. Orange acceleration chevron flaring from a bronze gauntlet. |
| [items_atk_up.png](../../assets/ui/abilities/items_atk_up.png) | Attack Power. Steel sword angled up with green arrow pointing up. |
| [items_bleed.png](../../assets/ui/abilities/items_bleed.png) | Bleed. Single ruby teardrop and two splashes. |
| [items_blink_focus.png](../../assets/ui/abilities/items_blink_focus.png) | Blink Focus. Bright green teleport flash with twin golden stars. |
| [items_blood_rush.png](../../assets/ui/abilities/items_blood_rush.png) | Blood Rush buff. A clenched red fist thrusting upwards in a scarlet flare. |
| [items_burn.png](../../assets/ui/abilities/items_burn.png) | Burn. Yellow-orange tongue of flame in red. |
| [items_cd_focus.png](../../assets/ui/abilities/items_cd_focus.png) | Cooldown Focus. Bright cyan magical hourglass in a blue burst. |
| [items_chilled.png](../../assets/ui/abilities/items_chilled.png) | Chilled. Jagged sharp white and blue icicles. |
| [items_counter_strike.png](../../assets/ui/abilities/items_counter_strike.png) | Counter Strike. Looping orange slash flaring to a yellow star. |
| [items_curse.png](../../assets/ui/abilities/items_curse.png) | Curse debuff. Dark amethyst skull with violet rim and shadow tendrils. |
| [items_deep_wound.png](../../assets/ui/abilities/items_deep_wound.png) | Deep Wound. Three bright red claw marks slashed across a ruby heart. |
| [items_def_up.png](../../assets/ui/abilities/items_def_up.png) | Defense Up. Silver shield and green up chevron. |
| [items_displ_immune.png](../../assets/ui/abilities/items_displ_immune.png) | Displacement Immune. Emerald glowing silhouette of an armored warrior braced arms out. |
| [items_druid_regen.png](../../assets/ui/abilities/items_druid_regen.png) | Druid Regen. White blooming lily with vibrant green leaves. |
| [items_execution_window.png](../../assets/ui/abilities/items_execution_window.png) | Execution Window. Glowing orange humanoid silhouette with an upward finisher flare. |
| [items_flow.png](../../assets/ui/abilities/items_flow.png) | Flow. Water blue flowing helix enveloping a glowing cyan gem. |
| [items_guard_cut.png](../../assets/ui/abilities/items_guard_cut.png) | Guard Cut debuff. Pale blue shield with orange gash and red downward chevron. |
| [items_harvest_heal.png](../../assets/ui/abilities/items_harvest_heal.png) | Harvest Heal. Shining white rose skull in a red heart with healing glint. |
| [items_harvest_heal_empowered.png](../../assets/ui/abilities/items_harvest_heal_empowered.png) | Harvest Heal empowered. Gold radiant skull on a red heart with two golden wings. |
| [items_impale_slow.png](../../assets/ui/abilities/items_impale_slow.png) | Impale Slow. Icy blue spikes pinning a leather boot. |
| [items_interrupt_guard.png](../../assets/ui/abilities/items_interrupt_guard.png) | Interrupt Guard. A bronze fist with warm golden highlights. |
| [items_life_decay.png](../../assets/ui/abilities/items_life_decay.png) | Life Decay. Dark violet skull with crumbling lower jaw and orange rim. |
| [items_lifesteal.png](../../assets/ui/abilities/items_lifesteal.png) | Lifesteal. Bright green magic siphon curling around a silver blade. |
| [items_march.png](../../assets/ui/abilities/items_march.png) | Ramp Run. Bronze plated leather boot with radiant speed streaks. |
| [items_measured_swing.png](../../assets/ui/abilities/items_measured_swing.png) | Measured Swing buff. Silver sword with golden energy sparkling along the edge. |
| [items_poison.png](../../assets/ui/abilities/items_poison.png) | Poison Stack. Stoppered flask with bubbling toxic green liquid. |
| [items_rattled.png](../../assets/ui/abilities/items_rattled.png) | Rattled. Staggering orange silhouette of a dazed figure with concussion stars. |
| [items_reaper_lifesteal.png](../../assets/ui/abilities/items_reaper_lifesteal.png) | Reaper Lifesteal. White skull within a red curling scythe swoosh. |
| [items_revenge.png](../../assets/ui/abilities/items_revenge.png) | Revenge Stack. Two crossed blood red blades with crimson flash. |
| [items_root.png](../../assets/ui/abilities/items_root.png) | Nature Root. Tangled loop of green thorned vines. |
| [items_shattered_defense.png](../../assets/ui/abilities/items_shattered_defense.png) | Shattered Defense. Shattered silver shield breaking into two halves with red down arrow. |
| [items_shield.png](../../assets/ui/abilities/items_shield.png) | Guarded Shield. Round blue gemstone aegis with golden star deflecting a strike. |
| [items_silence.png](../../assets/ui/abilities/items_silence.png) | Silenced. Copper orange crossed bars over dark mask mouth. |
| [items_sk_power_down.png](../../assets/ui/abilities/items_sk_power_down.png) | Skill Power Down. Bold purple magic arrow pointing DOWN with brilliant lavender tip. |
| [items_sk_power_up.png](../../assets/ui/abilities/items_sk_power_up.png) | Skill Power Up. Bold purple magic arrow pointing UP with brilliant lavender tip. |
| [items_spd_down.png](../../assets/ui/abilities/items_spd_down.png) | Wall Slow. Amber figure straining against crimson energy bars. |
| [items_spd_up.png](../../assets/ui/abilities/items_spd_up.png) | Speed Up. Vivid green running figure with bright speed streaks. |
| [items_stun.png](../../assets/ui/abilities/items_stun.png) | Stun. Purple lightning bolt and gold stars spiraling around a dazed head. |
| [items_timed_block.png](../../assets/ui/abilities/items_timed_block.png) | Timed Block buff. Blue shield with a vertical bright cyan parry flash. |
| [items_torn_guard.png](../../assets/ui/abilities/items_torn_guard.png) | Torn Guard. Sapphire shield with diagonal torn slash and bright red down arrow. |
| [items_touch_of_nature.png](../../assets/ui/abilities/items_touch_of_nature.png) | Touch of Nature. Bright green medicinal leaves in a swirl of emerald light. |
| [items_veilstitch.png](../../assets/ui/abilities/items_veilstitch.png) | Veilstitch. Ivory winged star over a twisting purple spell thread. |
| [items_verdant.png](../../assets/ui/abilities/items_verdant.png) | Verdant. Two overlapping green leaves with emerald speed trails. |
