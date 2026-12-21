#!/usr/bin/env python3
"""Generate ability family skeletons, tier wrappers, and the ability registry.

Existing family `mod.rs` files and existing tier files are left alone so the
hand-written plugins are never overwritten. The generated module block in
`src/game/combat/abilities/mod.rs` and the registry file are rewritten.
"""
from pathlib import Path
import json
import re

REPO = Path(__file__).resolve().parents[2]
BACKEND = Path(__file__).resolve().parents[1]
ABILITIES = json.loads((REPO / "data/combat/abilities.json").read_text())
ABILITIES_DIR = BACKEND / "src/game/combat/abilities"

SELF_SKILLS = {
    "chood_focus",
    "coif_cleanse",
    "kite_guarded_advance",
    "lboots_dash",
    "leggings_kick",
    "lhelmet_hunters_speed",
    "life_charge",
    "mail_hauberk_revenge",
    "mboots_run_away",
    "pants_haste",
    "pboots_charge",
    "phelmet_iron_will",
    "plate_chestplate_guardian",
    "pleggings_brace",
    "robe_time_skip",
    "round_bash",
    "shoes_blink",
    "tower_wall",
    "tunic_vanish",
}


def ident(key: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in key.split("_"))


def upper(key: str) -> str:
    return "_".join(part.upper() for part in key.split("_"))


def families():
    result: dict[str, list[int]] = {}
    for key in ABILITIES:
        match = re.match(r"(.+)_t([1-6])$", key)
        if match is None:
            continue
        family, tier = match.group(1), int(match.group(2))
        result.setdefault(family, []).append(tier)
    return result


def attack_skeleton(family: str) -> str:
    tiers = "\n".join(f"pub mod t{tier};" for tier in sorted(families()[family]))
    return f'''//! {family.replace("_", " ").capitalize()} tiers.

{tiers}

use crate::events::event::Event;
use crate::game::combat::abilities::attack::{{self, AttackBehavior}};
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

struct Hooks;

impl AttackBehavior for Hooks {{}}

static HOOKS: Hooks = Hooks;

pub fn resolve(ctx: &AbilityCtx<'_>, tier: i32) -> Vec<Event> {{
    attack::resolve(ctx, tier, &HOOKS)
}}

pub fn after_hit(ctx: &AbilityCtx<'_>, tier: i32, hit: &HitReport) -> Vec<Event> {{
    attack::after_hit(ctx, tier, hit, &HOOKS)
}}

pub fn on_kill(ctx: &AbilityCtx<'_>, tier: i32, hit: &HitReport) -> Vec<Event> {{
    attack::on_kill(ctx, tier, hit, &HOOKS)
}}

pub fn validate(_ctx: &AbilityCtx<'_>, _tier: i32) -> Result<(), String> {{
    Ok(())
}}

pub fn before_resolve(
    _ctx: &AbilityCtx<'_>,
    _tier: i32,
) -> Result<Vec<Event>, String> {{
    Ok(Vec::new())
}}

pub fn after_use(_ctx: &AbilityCtx<'_>, _tier: i32) -> Vec<Event> {{
    Vec::new()
}}
'''


def self_skeleton(family: str) -> str:
    tiers = "\n".join(f"pub mod t{tier};" for tier in sorted(families()[family]))
    return f'''//! {family.replace("_", " ").capitalize()} tiers.

{tiers}

use crate::events::event::Event;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

pub fn validate(_ctx: &AbilityCtx<'_>, _tier: i32) -> Result<(), String> {{
    Ok(())
}}

pub fn before_resolve(
    _ctx: &AbilityCtx<'_>,
    _tier: i32,
) -> Result<Vec<Event>, String> {{
    Ok(Vec::new())
}}

pub fn resolve(_ctx: &AbilityCtx<'_>, _tier: i32) -> Vec<Event> {{
    Vec::new()
}}

pub fn after_hit(_ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {{
    Vec::new()
}}

pub fn on_kill(_ctx: &AbilityCtx<'_>, _tier: i32, _hit: &HitReport) -> Vec<Event> {{
    Vec::new()
}}

pub fn after_use(_ctx: &AbilityCtx<'_>, _tier: i32) -> Vec<Event> {{
    Vec::new()
}}
'''


def tier_skeleton(family: str, tier: int) -> str:
    struct = ident(f"{family}_t{tier}")
    title = family.replace("_", " ").capitalize()
    return f'''//! {title} tier {tier}.

use crate::events::event::Event;
use crate::game::combat::abilities::AbilityBehavior;
use crate::game::combat::core::context::AbilityCtx;
use crate::game::combat::state::action::HitReport;

pub struct {struct};

impl AbilityBehavior for {struct} {{
    fn validate(&self, view: &AbilityCtx<'_>) -> Result<(), String> {{
        super::validate(view, view.tier)
    }}

    fn before_resolve(&self, ctx: &AbilityCtx<'_>) -> Result<Vec<Event>, String> {{
        super::before_resolve(ctx, ctx.tier)
    }}

    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {{
        super::resolve(ctx, ctx.tier)
    }}

    fn after_hit(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {{
        super::after_hit(ctx, ctx.tier, hit)
    }}

    fn on_kill(&self, ctx: &AbilityCtx<'_>, hit: &HitReport) -> Vec<Event> {{
        super::on_kill(ctx, ctx.tier, hit)
    }}

    fn after_use(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {{
        super::after_use(ctx, ctx.tier)
    }}
}}
'''


def main() -> None:
    found = families()
    for family in sorted(found):
        folder = ABILITIES_DIR / family
        folder.mkdir(parents=True, exist_ok=True)
        module = folder / "mod.rs"
        if not module.exists():
            module.write_text(
                self_skeleton(family) if family in SELF_SKILLS else attack_skeleton(family)
            )
        for tier in found[family]:
            path = folder / f"t{tier}.rs"
            if not path.exists():
                path.write_text(tier_skeleton(family, tier))

    module_names = sorted(found)
    module_block = "\n".join(f"pub mod {family};" for family in module_names)
    mod_path = ABILITIES_DIR / "mod.rs"
    text = mod_path.read_text()
    text = re.sub(
        r"// BEGIN GENERATED MODULES\n.*?// END GENERATED MODULES",
        "// BEGIN GENERATED MODULES\n" + module_block + "\n// END GENERATED MODULES",
        text,
        flags=re.S,
    )
    mod_path.write_text(text)

    statics = []
    entries = []
    for key in sorted(ABILITIES):
        if key == "melee_auto_attack":
            entries.append(('"melee_auto_attack"', "&crate::game::combat::abilities::melee_auto_attack::MeleeAutoAttack"))
            continue
        family = re.sub(r"_t[1-6]$", "", key)
        struct = ident(key)
        static = upper(key)
        path = f"crate::game::combat::abilities::{family}::t{key[-1]}::{struct}"
        statics.append(f"static {static}: {path} = {path};")
        entries.append((f'"{key}"', f"&{static}"))

    lines = [
        "//! Generated registry of active ability tier plugins.",
        "//! Run `tools/generate_ability_plugins.py` after changing the catalog.",
        "",
        "use super::AbilityBehavior;",
        "",
    ]
    lines += statics
    lines += ["", "static REGISTRY: &[(&str, &dyn AbilityBehavior)] = &["]
    for name, value in entries:
        lines.append(f"    ({name}, {value}),")
    lines += [
        "];",
        "",
        "pub fn get(key: &str) -> Option<&'static dyn AbilityBehavior> {",
        "    REGISTRY",
        "        .iter()",
        "        .find(|(name, _)| *name == key)",
        "        .map(|(_, behavior)| *behavior)",
        "}",
        "",
        "pub fn keys() -> impl Iterator<Item = &'static str> {",
        "    REGISTRY.iter().map(|(name, _)| *name)",
        "}",
        "",
    ]
    (ABILITIES_DIR / "registry.rs").write_text("\n".join(lines))
    print(f"wrote {len(found)} families and {len(entries)} ability plugins")


if __name__ == "__main__":
    main()
