#!/usr/bin/env python3
"""Generate one effect module per catalog key and the effect registry.

Special behavior files are hand written and mapped here by key or prefix.
Every other key gets a module that forwards to the generic stat modifier.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().parents[1] / "src"
EFFECT_DIR = SOURCE / "game/combat/effects"
DATA = ROOT / "data/combat/effects.json"

DOT = {"bleed", "burn", "curse_dot", "embercoil_burn", "poison_stack"}
HEAL = {"druid_regen", "mossbound_heal", "regen_run", "rejuvenation", "touch_of_nature"}
FAMILY_PREFIXES = {
    "nullstone_amulet_": "nullstone_amulet",
    "stormglass_amulet_": "stormglass_amulet",
    "sunward_amulet_": "sunward_amulet",
    "veilstitch_amulet_": "veilstitch_amulet",
    "verdant_amulet_": "verdant_amulet",
}
EXACT = {
    "blink_focus": "blink_focus",
    "counter_strike": "counter_strike",
    "bulwark_shield": "bulwark_shield",
    "displacement_immune": "displacement_immune",
    "guard_cut": "guard_cut",
    "interrupt_guard": "interrupt_guard",
    "iron_will_cc_guard": "iron_will_cc_guard",
    "ramp_run": "ramp_run",
    "revenge_stack": "revenge_stack",
    "timed_block": "timed_block",
}

SPECIAL_MODULES = sorted(
    set(EXACT.values())
    | set(FAMILY_PREFIXES.values())
    | {"dot", "heal_tick"}
)


def module_for(key: str) -> str:
    if key in EXACT:
        return EXACT[key]
    for prefix, module in FAMILY_PREFIXES.items():
        if key.startswith(prefix):
            return module
    if key in DOT:
        return "dot"
    if key in HEAL:
        return "heal_tick"
    return key


def main() -> None:
    effects = json.loads(DATA.read_text())
    keys = sorted(effects)
    modules = {}
    for key in keys:
        modules.setdefault(module_for(key), []).append(key)

    generated = []
    for key in keys:
        module = module_for(key)
        if module != key or module in SPECIAL_MODULES:
            continue
        generated.append(module)
        path = EFFECT_DIR / f"{module}.rs"
        if path.exists():
            continue
        path.write_text(
            "//! Generic stat modifiers for this effect.\n\n"
            "pub static BEHAVIOR: crate::game::combat::effects::stat_effect::StatEffect =\n"
            "    crate::game::combat::effects::stat_effect::StatEffect;\n"
        )

    mod_path = EFFECT_DIR / "mod.rs"
    text = mod_path.read_text()
    begin = "// BEGIN GENERATED MODULES\n"
    end = "// END GENERATED MODULES"
    if begin not in text or end not in text:
        raise SystemExit("mod.rs is missing the generated module markers")
    before, rest = text.split(begin, 1)
    _, after = rest.split(end, 1)
    rows = "".join(f"pub mod {name};\n" for name in sorted(generated))
    mod_path.write_text(before + begin + rows + end + after)

    registry = [
        "//! Generated effect registry. Run tools/generate_effect_plugins.py after",
        "//! changing data/combat/effects.json.",
        "",
        "use crate::game::combat::effects::EffectBehavior;",
        "",
        "static REGISTRY: &[(&str, &dyn EffectBehavior)] = &[",
    ]
    for key in keys:
        module = module_for(key)
        registry.append(
            f'    ("{key}", &crate::game::combat::effects::{module}::BEHAVIOR),'
        )
    registry.extend(
        [
            "];",
            "",
            "pub fn get(effect_id: &str) -> Option<&'static dyn EffectBehavior> {",
            "    REGISTRY.iter().find(|(name, _)| *name == effect_id).map(|(_, behavior)| *behavior)",
            "}",
            "",
            "pub fn keys() -> impl Iterator<Item = &'static str> {",
            "    REGISTRY.iter().map(|(name, _)| *name)",
            "}",
            "",
        ]
    )
    (EFFECT_DIR / "registry.rs").write_text("\n".join(registry))


if __name__ == "__main__":
    main()
