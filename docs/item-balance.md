# Item balance

What gear adds to a hero, how it turns into damage, and where to change it.

## Where the numbers are

- [equipment.json](../data/equipment.json) holds the stats of every item and tier. The **Items** page of the admin panel edits it, and an edit counts in fights right away. Server updates keep those edits.
- `BASE_STATS` in [combat.rs](../backend_v2/src/game/models/combat.rs) is the hero without gear. `stats` in [item_catalog.gd](../scripts/item_catalog.gd) repeats it for the character window.
- [abilities.json](../data/combat/abilities.json) holds the weapon's own damage (`base_power`) and how much of the attack or skill power counts.

The game client ships its own copy of `equipment.json`. Item cards show new numbers only after a client release.

## Without gear

| Health | Attack | Skill power | Defense | Health regeneration |
|---|---|---|---|---|
| 200 | 10 | 10 | 10 | 1 |

## The formulas

Flat stats from all worn items add up. Percentages add up too and then multiply the flat total.

```
attack      = (10 + flat attack) * (1 + attack % / 100)
hit         = weapon damage + attack            normal attack
            = skill damage + skill power        skill
damage      = hit * 100 / (100 + defense)       at least 1
speed       = (100 + flat attack speed) * (1 + attack speed % / 100)
swing time  = 1.5 s * 100 / speed
cooldown    = base * (1 - cooldown reduction % / 100)
```

- Shields absorb damage before defense counts.
- Every point of defense adds 1% of the health in extra survival. 100 defense halves the damage, 200 leaves a third.
- All weapons share the 1.5 seconds, so a fast or slow weapon is one with a high or low `combat_speed`, its flat attack speed. `combat_speed_percent` is the boost on top. The time to finish a swing or shot and the 0.5 second global cooldown limit it at very high speeds.
- Bleed, poison, burn and curse ignore defense. Bleed also takes 1% of the target's maximum health per second.
- The trident hits three times with its normal attack and its skill. Each hit counts 34% of the attack or skill power.
- The curse staff does no damage on the hit. Its curse ticks every 3 seconds for its stacks plus 10% (tier 1) to 35% (tier 6) of the attack, so the staff has far more attack than others.

## Armor

Lighter armor trades health and defense for speed, attack and skill power. A full set of four pieces at tier 6 adds:

| Set | Health | Defense | Attack | Skill power | Attack speed % | Movement speed % |
|---|---|---|---|---|---|---|
| Cloth | +950 | +8 | +100 | +146 | +25 | +15 |
| Leather | +1100 | +15 | +53 | +20 | +15 | +20 |
| Mail | +1350 | +60 | +45 | +15 | 0 | +5 |
| Plate | +1600 | +74 | +18 | 0 | -10 | 0 |

Total health in a full set, with the 200 of the hero:

| Set | T1 | T2 | T3 | T4 | T5 | T6 |
|---|---|---|---|---|---|---|
| Cloth | 375 | 465 | 575 | 735 | 925 | 1150 |
| Leather | 400 | 505 | 640 | 815 | 1035 | 1300 |
| Mail | 440 | 575 | 740 | 955 | 1225 | 1550 |
| Plate | 490 | 645 | 840 | 1100 | 1415 | 1800 |

The chest has 40% of a set's base stats, the legs 25%, the helmet 20% and the boots 15%. A tower shield adds up to 200 health, which brings the toughest build to about 2000.

## Weapons

| Kind | Weapon | Attack T1 | Attack T6 | Skill power T6 | Base attack speed | Own boost T6 |
|---|---|---|---|---|---|---|
| Fast | Katana | +8 | +60 | +60 | +30 | +10% |
| Fast | Scimitar | +4 | +45 | +60 | +30 | +10% |
| Fast | Recurve bow | +8 | +85 | +60 | +30 | +10% |
| Balanced | Arming sword | +15 | +120 | +70 | 0 | 0% |
| Balanced | Longsword | +15 | +120 | +70 | 0 | 0% |
| Balanced | Flail | +14 | +120 | +70 | 0 | 0% |
| Balanced | Trident | +14 | +115 | +70 | 0 | 0% |
| Heavy | Mace | +22 | +190 | +60 | -25 | +5% |
| Heavy | Waraxe | +22 | +190 | +60 | -25 | 0% |
| Heavy | Scythe | +22 | +190 | +80 | -25 | 0% |
| Heavy | Long spear | +19 | +160 | +80 | -25 | 0% |
| Heavy | Great bow | +19 | +160 | +60 | -25 | +5% |
| Staff | Loop staff | +9 | +90 | +160 | 0 | +5% |
| Staff | S staff | +11 | +110 | +140 | 0 | 0% |
| Staff | Curse staff | +30 | +300 | +260 | 0 | 0% |

Flat attack from armor and jewelry helps fast weapons most, because it counts on every swing. The base attack speed is the same in every tier.

## Shields, amulets and rings

- **Shields** go from the aspis (attack, little health) over the round and kite shield to the tower shield (health and defense).
- **Amulets** add a small amount of the stat they are about.
- **Rings** have no base stats of their own. They keep the single bonus they always had.
- **Tools and wings** have none.

## Growth by tier

| Share of the tier 6 value | T1 | T2 | T3 | T4 | T5 | T6 |
|---|---|---|---|---|---|---|
| Health | 18% | 28% | 40% | 56% | 76% | 100% |
| Attack, skill power, defense | 10% | 18% | 30% | 47% | 70% | 100% |

The older bonuses on top, such as cooldown reduction and the percentages, grow more slowly.

## Monsters

Monsters that wear items get the same attack, skill power, defense and speed from them. Their health is set on the Monsters page and does not change with gear.

## Checking a change

Two tests in [gear_damage_tests.rs](../backend_v2/src/events/handlers/combat/gear_damage_tests.rs) print numbers from the real fight code. Run them in `backend_v2`:

```sh
cargo test --lib weapon_table -- --ignored --nocapture
cargo test --lib build_table -- --ignored --nocapture
```

`weapon_table` prints the damage per second of each weapon for a given attack and speed. `build_table` prints each full build and how many seconds of normal attacks it needs to kill every other build. Skills are not part of it.
