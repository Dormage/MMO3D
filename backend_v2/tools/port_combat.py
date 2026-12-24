#!/usr/bin/env python3
"""Build data/combat from MMO content and MMO3D item and monster data.

Run from anywhere:

    python3 backend_v2/tools/port_combat.py

The script reads ../MMO for ability and effect definitions. It also normalizes
data/equipment.json by moving passive amulet skill ids into a passives list and
adding the two MMO3D ring passives. It then derives data/combat/monsters.json
from the MMO3D model, build, and private item files.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MMO = ROOT.parent / "MMO"

AMULET_PREFIXES = (
    "sunward_amulet_",
    "stormglass_amulet_",
    "nullstone_amulet_",
    "veilstitch_amulet_",
    "verdant_amulet_",
)
RING_PASSIVES = {"mossbound_ring", "starling_ring"}

PER_SOURCE = {
    "curse_dot",
    "bleed",
    "burn",
    "poison_stack",
    "rattled",
    "guard_cut",
    "torn_guard",
    "shattered_defense",
    "life_decay",
    "disrupt",
}

MAX_STACKS = {
    "guard_cut": 10,
    "torn_guard": 10,
    "life_decay": 10,
    "bleed": 50,
    "poison_stack": 50,
    "curse_dot": 50,
    "burn": 5,
    "revenge_stack": 50,
    "touch_of_nature": 50,
    "confident_shot": 2147483647,
    "kite_guard": 6,
    "hunters_speed": 8,
    "focus_attack_power": 8,
    "focus_skill_power": 8,
    "iron_will": 8,
    "cooldown_focus": 8,
    "lifesteal": 8,
    "trained_shot": 5,
    "measured_swing": 3,
    "ramp_run": 12,
    "tower_bubble": 1000,
    "guardian_shield": 1000,
    "patch_up_shield": 1000,
    "bulwark_shield": 1000,
    "small_shield": 1000,
    "guarded_shield": 1000,
    "absorb_heal_shield": 1000,
    "disrupt": 3,
}

# These effects mention a shield in their text but do not absorb damage.
NOT_SHIELDS = {"shattered_defense", "shield_bash_stun", "interrupt_guard"}

SOFT_DEBUFFS = {
    "guard_cut",
    "torn_guard",
    "bleed",
    "deep_wound",
    "shattered_defense",
    "rattled",
    "impale_slow",
    "lunge_slow",
    "crystal_shatter",
    "crystal_shatter_empowered",
    "chilled",
    "aimed_slow",
    "piercing_slow",
    "wall_slow",
    "exposed",
    "heel_crush",
    "boot_charge",
    "brookglass_step",
    "ironroot_bind",
    "poison_stack",
    "trident_slow",
    "spear_slow",
    "damage_weakened",
    "curse_dot",
    "life_decay",
    "burn",
    "bow_slow_stack",
    "disrupt",
}

TRIGGER = {
    "sunward_amulet": "skill_cast",
    "nullstone_amulet": "skill_cast",
    "veilstitch_amulet": "skill_cast",
    "verdant_amulet": "skill_cast",
    "stormglass_amulet": "hit",
    "mossbound_ring": "rest",
    "starling_ring": "run",
    "disrupt": "skill_cast",
    "revenge_stack": "hit_taken",
}

# Description tokens use display values. These entries keep the legacy combat
# formulas where the displayed number or percentage differs from the runtime
# modifier, and they supply values for effects whose description has no token.
EFFECT_VALUES = {
    "guard_cut": {"defense:flat": -3},
    "torn_guard": {"defense:flat": -10},
    "kite_guard": {"defense:flat": 6},
    "tower_wall": {"defense:flat": 30},
    "shattered_defense": {"defense:flat": -15},
    "iron_will": {"defense:final_percent": 5},
    "focus_attack_power": {"attack_power:final_percent": 5},
    "focus_skill_power": {"skill_power:percent": 5},
    "disrupt": {"skill_power:percent": -5},
    "hunters_speed": {"combat_speed:flat": 5},
    "flow": {"combat_speed:flat": 30},
    "trained_shot": {"combat_speed:flat": 5},
    "revenge_stack": {"attack_power:flat": 2},
    "confident_shot": {"attack_power:flat": 3},
    "hollow_moon": {"attack_power:flat": 5},
    "damage_weakened": {"attack_power:base_percent": -5},
    "cooldown_focus": {"cooldown_reduction:flat": 5},
    "rattled": {"cooldown_reduction:flat": -15},
    "lifesteal": {"lifesteal:flat": 5},
    "run_away": {"move_speed:flat": 50},
    "ramp_run": {"move_speed:flat": 5},
    "lunge_recovery": {"move_speed:flat": -20},
    "wall_slow": {"move_speed:flat": -50},
    "impale_slow": {"move_speed:flat": -20},
    "chilled": {"move_speed:flat": -10},
    "trident_slow": {"move_speed:flat": -18},
    "spear_slow": {"move_speed:flat": -6},
    "lunge_slow": {"move_speed:flat": -25},
    "leg_brace": {"defense:flat": 8, "move_speed:flat": -15},
    "haste": {"move_speed:flat": 20, "combat_speed:flat": 15},
    "recurve_rhythm": {"combat_speed:flat": 5},
    "life_decay": {"max_hp:final_percent": -8},
    "defiance_guard": {"defense:flat": 8},
    "exposed": {"defense:flat": -5},
    "ironroot_bind": {"defense:flat": -4},
}
for _tier in range(1, 7):
    MAX_STACKS[f"veilstitch_skill_speed_t{_tier}"] = _tier + 2
    MAX_STACKS[f"verdant_skill_speed_t{_tier}"] = _tier + 2
    EFFECT_VALUES[f"veilstitch_skill_speed_t{_tier}"] = {"combat_speed:flat": 5}
    EFFECT_VALUES[f"verdant_skill_speed_t{_tier}"] = {"move_speed:flat": 5}

STAT_TOKEN_TARGETS = {
    "attack_power": "attack_power:flat",
    "attack_power_percent": "attack_power:base_percent",
    "defense": "defense:flat",
    "defense_percent": "defense:base_percent",
    "skill_power_percent": "skill_power:percent",
    "combat_speed": "combat_speed:flat",
    "move_speed": "move_speed:flat",
    "cooldown_reduction": "cooldown_reduction:flat",
    "lifesteal": "lifesteal:flat",
    "max_hp": "max_hp:flat",
    "base_regen": "base_regen:flat",
}


def load_json(path: Path):
    return json.loads(path.read_text())


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def animation(row):
    value = row.get("application_animation")
    if not value:
        return None
    return {
        "animate_layer": value.get("animate_layer", ""),
        "animation_id": value.get("animation_id", 0),
        "animation_color": value.get("animation_color", 0),
        "animate_on": value.get("animate_on", ""),
    }


def active_ability(row, kind: str) -> dict:
    return {
        "id": row["id"],
        "name": row.get("name", row["id"]),
        "description": row.get("description", ""),
        "kind": kind,
        "damage_type": row.get("type", "physical"),
        "targeting": row.get("targeting", "target"),
        "trigger_range": row.get("trigger_range", 0),
        "resolve_range": row.get("resolve_range", 0),
        "cast_time_ms": row.get("cast_time_ms", 0),
        "execution_time_ms": row.get("execution_time_ms", 0),
        "cooldown_ms": row.get("cooldown_ms", 0),
        "base_power": row.get("base_power", 0),
        "attack_power_multiplier": row.get("attack_power_multiplier", 0.0),
        "skill_power_multiplier": row.get("skill_power_multiplier", 0.0),
        "icon": row.get("icon"),
        "animation": animation(row),
    }


def effect_row(row: dict, *, carrier: bool, trigger: str | None, hidden: bool) -> dict:
    key = row["id"]
    tags = list(row.get("tags", []))
    if key.endswith("_stun") and "stun" not in tags:
        tags.append("stun")
    if key == "nature_root" and "root" not in tags:
        tags.append("root")
    if key in NOT_SHIELDS:
        tags = [tag for tag in tags if tag != "shield"]
    if key in SOFT_DEBUFFS and "soft_debuff" not in tags:
        tags.append("soft_debuff")
    if carrier and "passive" not in tags:
        tags.append("passive")
    policy = "ignore_if_present" if carrier else "add_stack"
    if key == "poison_stack":
        consume = "on_tick"
    elif key == "disrupt":
        consume = "on_skill_cast"
    else:
        consume = "none"
    return {
        "id": key,
        "name": row.get("name", key),
        "description": row.get("description", row.get("summary", "")),
        "target": row.get("target", "self"),
        "duration_ms": row.get("duration_ms", 0),
        "tick_interval_ms": row.get("tick_interval_ms", 0),
        "period_ms": 0 if key == "disrupt" else 300 if key == "curse_dot" else 50 if key == "ramp_run" else 100,
        "refresh_duration": bool(row.get("refresh_duration", False)),
        "max_stacks": 1 if carrier else MAX_STACKS.get(key, 1),
        "stack_scope": "per_source"
        if carrier or key in PER_SOURCE
        else "per_target",
        "stack_policy": policy,
        "consume_trigger": consume,
        "tags": tags,
        "icon": row.get("icon"),
        "animation": animation(row),
        "hidden": hidden or carrier,
        "carrier": carrier,
        "trigger": trigger,
        "damage": row.get("damage"),
        "healing": row.get("healing"),
        "values": effect_values(row),
    }


def effect_values(row: dict) -> dict[str, int]:
    key = row["id"]
    values: dict[str, int] = {}
    for match in re.finditer(
        r"\[\[stat:([a-z_]+):(-?\d+)", row.get("description", "")
    ):
        target = STAT_TOKEN_TARGETS.get(match.group(1))
        if target is not None:
            values[target] = values.get(target, 0) + int(match.group(2))
    values.update(EFFECT_VALUES.get(key, {}))
    return values


def build_abilities(effects: dict) -> dict:
    rows = {}
    for filename, root, kind in (
        ("attacks.yml", "attacks", "attack"),
        ("skills.yml", "skills", "skill"),
    ):
        for row in yaml.safe_load((MMO / "content" / filename).read_text())[root]:
            if row.get("type") == "passive":
                assert row["id"] in effects, row["id"]
                continue
            row_id = row["id"]
            assert row_id not in rows, row_id
            rows[row_id] = active_ability(row, kind)
    return rows


def monster_ability(item_name: str, item: dict) -> tuple[str, dict]:
    tier = key_tier(item_name)
    base = item.get("attack") or ""
    if not base:
        raise RuntimeError(f"private item {item_name} has no attack")
    key = f"{base}_t{tier}"
    reach = float(item.get("reach") or 0)
    windup = int(item.get("windup_ms") or 0)
    return key, {
        "id": key,
        "name": item.get("name", base),
        "description": "Monster attack.",
        "kind": "attack",
        "damage_type": "physical",
        "targeting": "target",
        "trigger_range": math.ceil(reach),
        "resolve_range": 0,
        "cast_time_ms": windup,
        "execution_time_ms": 0,
        "cooldown_ms": 0,
        "base_power": int(item.get("base_power") or 0),
        "attack_power_multiplier": 0.0,
        "skill_power_multiplier": 1.0,
        "icon": None,
        "animation": None,
    }


def build_monster_abilities() -> dict:
    private = load_json(ROOT / "server" / "monster_items.json")
    rows = {}
    for name, item in private.items():
        if not item.get("attack"):
            continue
        key, row = monster_ability(name, item)
        if key in rows:
            raise RuntimeError(f"duplicate monster ability {key}")
        rows[key] = row
    return rows


def build_effects() -> dict:
    rows = {}
    for row in yaml.safe_load((MMO / "content" / "effects.yml").read_text())[
        "effects"
    ]:
        key = row["id"]
        assert key not in rows, key
        tags = row.get("tags", [])
        carrier = "passive" in tags
        trigger = TRIGGER.get(key)
        if trigger is None:
            for prefix, value in TRIGGER.items():
                if key.startswith(prefix + "_"):
                    trigger = value
                    break
        rows[key] = effect_row(
            row,
            carrier=carrier,
            trigger=trigger,
            hidden=key == "disrupt",
        )

    current = load_json(ROOT / "data" / "abilities.json")
    for key, tags, trigger in (
        ("blood_contract", ["debuff", "ward"], None),
        ("sun_seal", ["debuff", "ward"], None),
        ("bone_prison", ["cc", "hard_control", "movement_impairing", "root", "prison"], None),
    ):
        row = current[key]
        rows[key] = effect_row(
            {
                "id": key,
                "name": row.get("name", key),
                "description": row.get("description", ""),
                "target": row.get("target", "enemy"),
                "duration_ms": row.get("duration_ms", 0),
                "icon": row.get("icon"),
                "tags": tags,
            },
            carrier=False,
            trigger=trigger,
            hidden=False,
        )

    rows["mossbound_ring"] = effect_row(
        {
            "id": "mossbound_ring",
            "name": "Mossbound Ring",
            "description": "Heals the wearer when resting below full health.",
            "target": "self",
            "duration_ms": 0,
            "tags": ["passive", "ring", "regeneration"],
        },
        carrier=True,
        trigger="rest",
        hidden=True,
    )
    rows["starling_ring"] = effect_row(
        {
            "id": "starling_ring",
            "name": "Starling Ring",
            "description": "Grants movement speed while running.",
            "target": "self",
            "duration_ms": 0,
            "tags": ["passive", "ring", "movement"],
        },
        carrier=True,
        trigger="run",
        hidden=True,
    )
    return rows


def normalize_equipment(effects: dict) -> None:
    path = ROOT / "data" / "equipment.json"
    equipment = load_json(path)
    for key, item in equipment.items():
        for tier in item.get("tiers", {}).values():
            skill = tier.get("skill")
            passives = list(tier.get("passives", []))
            if skill and skill.startswith(AMULET_PREFIXES):
                assert skill in effects, skill
                if skill not in passives:
                    passives.append(skill)
                del tier["skill"]
            if key in RING_PASSIVES:
                if key not in passives:
                    passives.append(key)
            if passives:
                tier["passives"] = passives
            else:
                tier.pop("passives", None)
    write_json(path, equipment)


def key_tier(key: str) -> int:
    if key.endswith("attack"):
        return 1
    digits = [c for c in key if c.isdigit()]
    return int(digits[-1]) if digits else 0


def gear_from_private(item: dict) -> dict:
    return {
        "stats": item.get("stats", {}),
        "attack": item.get("attack"),
        "skill": None,
        "reach": item.get("reach"),
        "windup_ms": item.get("windup_ms"),
        "interval_ms": item.get("interval_ms"),
        "base_power": item.get("base_power"),
        "enraged_windup_ms": item.get("enraged_windup_ms"),
        "enraged_interval_ms": item.get("enraged_interval_ms"),
        "ward_ms": item.get("ward_ms"),
        "nova_radius": item.get("nova_radius"),
        "nova_power": item.get("nova_power"),
        "nova_windup_ms": item.get("nova_windup_ms"),
        "bone_prison_ms": item.get("bone_prison_ms"),
        "area_event": item.get("area_event"),
        "effect": item.get("effect"),
        "stacks": item.get("stacks"),
    }


def gear_from_tier(tier: dict) -> dict:
    return {
        "stats": tier.get("stats", {}),
        "attack": tier.get("attack"),
        "skill": tier.get("skill"),
        "reach": None,
        "windup_ms": None,
        "interval_ms": None,
        "base_power": None,
        "enraged_windup_ms": None,
        "enraged_interval_ms": None,
        "ward_ms": None,
        "nova_radius": None,
        "nova_power": None,
        "nova_windup_ms": None,
        "bone_prison_ms": None,
        "area_event": None,
        "effect": None,
        "stacks": None,
    }


def load_models() -> dict:
    models = {}
    for region in (
        "town",
        "island",
        "graveyard",
        "desert",
        "wetlands",
        "ruins2",
        "sobioor",
        "dragon_lair",
    ):
        for model in load_json(ROOT / "data" / f"{region}_monsters.json")["actors"]:
            models[model["key"]] = model
    return models


def monster_row(species: str, model: dict, build: dict, private: dict, equipment: dict, abilities: dict, effects: dict) -> dict:
    equipped = {}
    slots = defaultdict(int)
    stats = defaultdict(int)
    basic = ""
    for name in build["build"]["items"]:
        if name in private:
            gear = gear_from_private(private[name])
            slot = "main_hand"
        else:
            base, _, tier_text = name.rpartition("_t")
            tier = int(tier_text)
            item = equipment[base]
            tier_row = item["tiers"][str(tier)]
            gear = gear_from_tier(tier_row)
            slot = item["slot"]
            if tier_row.get("attack"):
                basic = tier_row["attack"]
        if "resource_type" in gear["stats"]:
            raise RuntimeError(f"resource_type in {species} {name}")
        slots[slot] += 1
        if slots[slot] > (2 if slot == "ring" else 1):
            raise RuntimeError(f"too many {slot} in {species}")
        for key, value in gear["stats"].items():
            stats[key] += value
        equipped[name] = gear

    timing = {
        "reach": build.get("reach"),
        "windup_ms": build.get("windup_ms"),
        "interval_ms": build.get("interval_ms"),
        "base_power": None,
        "enraged_windup_ms": build.get("enraged_windup_ms"),
        "enraged_interval_ms": build.get("enraged_interval_ms"),
        "ward_ms": build.get("ward_ms"),
        "nova_radius": build.get("nova_radius"),
        "nova_power": build.get("nova_power"),
        "nova_windup_ms": build.get("nova_windup_ms"),
        "bone_prison_ms": build.get("bone_prison_ms"),
        "area_event": None,
        "effect": None,
        "stacks": None,
    }
    innate = ""
    innate_ability = ""
    innate_tier = 0
    area_event = ""
    on_hit = ""
    stacks = 0
    skills = []
    for name in build["items_usable_in_combat"]:
        gear = equipped.pop(name)
        if name in private:
            timing = gear
            innate = gear["attack"] or ""
            innate_tier = key_tier(name)
            innate_ability = f"{innate}_t{innate_tier}"
            if innate_ability not in abilities:
                raise RuntimeError(f"missing monster ability {innate_ability} for {species}")
            area_event = gear["area_event"] or ""
            on_hit = gear["effect"] or ""
            stacks = gear["stacks"] or 0
            if on_hit and (on_hit not in effects or stacks < 1):
                raise RuntimeError(f"missing on-hit effect {on_hit} for {species}")
        else:
            skill = gear["skill"]
            if not skill:
                raise RuntimeError(f"no skill for {species} {name}")
            if skill not in abilities:
                raise RuntimeError(f"missing ability {skill} for {species}")
            skills.append(skill)
    if any(name not in private for name in build["build"]["items"]):
        if basic and basic not in abilities:
            raise RuntimeError(f"missing basic {basic} for {species}")
        for skill in skills:
            if skill not in abilities:
                raise RuntimeError(f"missing skill {skill} for {species}")
    basic_row = abilities.get(basic) if basic else None
    if basic and basic_row is None:
        raise RuntimeError(f"missing basic row for {species}")
    if timing["reach"] is None:
        timing["reach"] = basic_row["trigger_range"] if basic_row else 0
    if timing["windup_ms"] is None:
        timing["windup_ms"] = (
            basic_row["cast_time_ms"] + basic_row["execution_time_ms"]
            if basic_row
            else 0
        )

    skill_power = 10 + stats["skill_power"]
    health = model.get("health", 500) + stats["max_hp"]
    attack = (10 + stats["attack_power"]) * (100 + stats["attack_power_percent"]) // 100
    defense = (10 + stats["defense"]) * (100 + stats["defense_percent"]) // 100
    tags = []
    if species == "veyl":
        tags.append("collector")
    if timing["ward_ms"]:
        tags.append("ward")
    if timing["bone_prison_ms"]:
        tags.append("prison")
    return {
        "id": species,
        "name": model.get("name", species),
        "glb": model.get("glb", ""),
        "health": health,
        "radius": model.get("radius", 0.4),
        "height": model.get("height", 0),
        "speed": model.get("speed"),
        "wander": model.get("wander"),
        "attack_chance": model.get("attack_chance"),
        "element": model.get("element"),
        "basic": basic,
        "skill": skills[0] if skills else "",
        "skills": skills,
        "reach": timing["reach"] or 0,
        "windup_ms": timing["windup_ms"] or 0,
        "interval_ms": timing["interval_ms"] or 0,
        "enraged_windup_ms": timing["enraged_windup_ms"] or 0,
        "enraged_interval_ms": timing["enraged_interval_ms"] or 0,
        "ward_ms": timing["ward_ms"] or 0,
        "nova_radius": timing["nova_radius"] or 0,
        "nova_power": timing["nova_power"] or 0,
        "nova_windup_ms": timing["nova_windup_ms"] or 0,
        "bone_prison_ms": timing["bone_prison_ms"] or 0,
        "attack": attack,
        "defense": defense,
        "skill_power": skill_power,
        "combat_speed": stats["combat_speed_percent"],
        "cooldown_reduction": stats["cooldown_reduction_percent"],
        "move_bonus": stats["move_speed_percent"],
        "regen": stats["base_regen"],
        "innate": innate,
        "innate_ability": innate_ability,
        "innate_tier": innate_tier,
        "area_event": area_event,
        "on_hit": on_hit,
        "on_hit_stacks": stacks,
        "immune_tags": ["stun", "silence", "root"] if species == "black_dragon" else [],
        "collector": species == "veyl",
        "ai": species,
        "tags": tags,
    }


def build_monsters(abilities: dict, effects: dict) -> dict:
    models = load_models()
    builds = load_json(ROOT / "server" / "monster_builds.json")
    private = load_json(ROOT / "server" / "monster_items.json")
    equipment = load_json(ROOT / "data" / "equipment.json")
    rows = {}
    for species, build in builds.items():
        model = models.get(species)
        if model is None:
            continue
        rows[species] = monster_row(species, model, build, private, equipment, abilities, effects)
    return rows


def main() -> None:
    effects = build_effects()
    abilities = build_abilities(effects)
    abilities.update(build_monster_abilities())
    normalize_equipment(effects)
    monsters = build_monsters(abilities, effects)
    write_json(ROOT / "data" / "combat" / "abilities.json", abilities)
    write_json(ROOT / "data" / "combat" / "effects.json", effects)
    write_json(ROOT / "data" / "combat" / "monsters.json", monsters)
    print(
        f"wrote {len(abilities)} abilities, {len(effects)} effects, "
        f"{len(monsters)} monsters"
    )


if __name__ == "__main__":
    main()
