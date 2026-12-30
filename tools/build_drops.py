"""Write the default drops of every monster and chest into backend_v2/data/monster_drops.json.

Each special ingredient has one home per tier: a placed monster of that tier it suits.
Monsters that are on no map yet get a few as a second source. This replaces the whole
file, so do not run it after editing drops in the admin panel of this checkout.
"""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
special = list(json.loads((root / "backend_v2/data/inventory.json").read_text())["SPECIAL"])
roster = json.loads((root / "backend_v2/data/monster_roster.json").read_text())["monsters"]

# How likely a kill gives any special ingredient, in percent, tier 1 to 5.
TOTAL = {1: 30, 2: 24, 3: 18, 4: 14, 5: 12}
# On no map of the live server on 30 December 2026, or just a single one.
UNPLACED = set("""bee piglet mole duck mama_elephant sirocco road_bowyer vampire_countess
    road_hexer tideclaw golem2 spire_drake papa_elephant""".split())
BOSS_GOLD = dict(veyl=235, ossivar=160, kharoz=155, vorrakh=155, orivane=155, eclipse_seraph=120, azure_dragon=70, prismarch=45)

ITEMS = {key: set(tags.split()) for key, tags in dict(
    straight_guard="human metal", razor_fang="fang beast", longblade_spine="bone reptile",
    crescent_fang="fang reptile", weighted_chain_link="metal human undead", stone_knuckle="stone",
    cleaver_horn="horn big", triple_barb="insect water", reaper_talon="wing claw undead",
    piercing_horn="horn insect", flexible_antler="horn forest", giant_sinew="big beast",
    serpent_rod="reptile magic", looped_focus="magic metal", prismatic_eye="eye crystal magic",
    bulwark_rim="metal shell stone", whisper_thread="undead magic insect", beast_hide="beast hide",
    chain_seed="metal human plant", plated_scale="shell reptile", gale_feather="wing sky",
    oath_ash="fire undead", brookglass_drop="water crystal", embercoil_scale="fire reptile",
    living_moss_clasp="plant forest swamp", starling_pinfeather="wing small", ironroot_knot="plant forest big",
    gilded_moth_wing="insect gold wing", hollow_moon_sliver="undead night crystal",
    thornsignet_briar="plant claw", delver_crystal="crystal cave stone", sunward_sigil="gold desert fire",
    veilthread_knot="undead cave magic", stormglass_splinter="sky crystal magic",
    verdant_seed="plant small forest", nullstone_chip="stone cave night").items()}
MONSTERS = {key: set(tags.split()) for key, tags in dict(
    bee="insect wing gold plant", bear_cub="beast hide forest claw small", piglet="beast hide small", mole="cave stone claw small",
    elephant_calf="big hide horn stone", duck="wing water small", lamb="horn hide plant small magic", peacock="wing eye small gold sky",
    sun_scarab="insect shell gold desert metal fire", opal_cobra="reptile fang crystal magic desert night",
    bear="beast big hide claw", mama_elephant="big hide horn", glass_stinger="insect crystal claw desert", sirocco="sky magic desert",
    dune_reaver="reptile claw desert gold", deer="horn forest plant", wolf="beast fang forest night", cinder_eye="eye fire magic",
    mire_harrower="swamp undead plant metal", slagback="shell stone fire metal", siltmaw="water swamp fang big",
    crystal_crocodile="crystal reptile shell", crystal_serpent="crystal reptile cave",
    papa_elephant="big hide horn", maw_of_dust="desert fang big", vesper_owl="wing night eye sky", golem1="stone big shell",
    bilewraith="undead swamp magic", pyre_herald="fire magic gold", khepra="insect gold shell desert", knellwing="wing undead claw",
    road_knife="human metal claw", road_bowyer="human forest", road_breaker="human big metal beast", gloomfang="fang cave night beast reptile",
    cindermaw="fire fang reptile big", vampire_countess="undead night fang", road_hexer="human magic undead", road_warden="human metal shell",
    aetherling="magic sky eye", cloudhart="horn sky beast hide forest", tideclaw="water claw shell", aurora_ray="water sky wing crystal",
    golem2="stone big metal", cinderclasp="fire cave metal insect stone", gloamstalker="night cave undead fang plant",
    giltwatch="metal gold human undead", golem3="stone big shell hide beast crystal", spire_drake="reptile wing fang sky",
    ice_queen="crystal magic water undead sky eye", veilbloom="plant cave insect forest night").items()}


def row(item, chance, tier=None):
    return {"item": item, **({"tier": tier} if tier else {}), "chance": chance}


def share(tier):
    """Give every ingredient to the placed monster of a tier it suits best, evenly."""
    placed = [m for m, r in roster.items() if r["tier"] == tier and r["rank"] == "normal" and m not in UNPLACED]
    found = {m: [] for m in placed}
    left = set(special)
    # Everybody picks in turn, the best match first.
    while left:
        for monster in placed:
            if left:
                best = max(sorted(left), key=lambda item: len(ITEMS[item] & MONSTERS[monster]))
                found[monster].append(best)
                left.remove(best)
    return found


assert set(ITEMS) == set(special), set(ITEMS) ^ set(special)
tables = {}
homes = {m: items for tier in TOTAL for m, items in share(tier).items()}
for monster, info in roster.items():
    if info["rank"] == "boss":
        tables[monster] = {"gold": BOSS_GOLD.get(monster, 5), "items": [row("primordial_shard", 100)]}
        continue
    items = homes.get(monster)
    if info["tier"] == 6:
        drops = [row("any_special", 10, 5)]
    else:
        items = items or sorted(special, key=lambda item: -len(ITEMS[item] & MONSTERS[monster]))[:4]
        drops = [row(item, round(TOTAL[info["tier"]] / len(items), 1)) for item in sorted(items, key=special.index)]
    tables[monster] = {"gold": 5, "items": [row("knowledge_essence", 100), *drops]}
for tier in range(1, 7):
    extra = [row("any_special", 100, 5)] * 2 if tier == 6 else [row("any_special", 100)]
    tables[f"chest_t{tier}"] = {"gold": 5, "gear": 100, "items": [row("knowledge_essence", 100), *extra]}
(root / "backend_v2/data/monster_drops.json").write_text(json.dumps(tables, indent=2) + "\n")
for tier in TOTAL:
    for monster, items in homes.items():
        if roster[monster]["tier"] == tier:
            print(tier, monster, len(items), ", ".join(items))
