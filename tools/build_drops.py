"""Write the default drops of every monster and chest into backend_v2/data/monster_drops.json.

Every monster drops two special ingredients of its own tier. An ingredient that no placed
monster of its tier drops is a very rare find on a placed monster one tier stronger, or on
the strongest bosses. Animals drop none. This replaces the whole file, so do not run it
after editing drops in the admin panel of this checkout.
"""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
special = list(json.loads((root / "backend_v2/data/inventory.json").read_text())["SPECIAL"])
roster = json.loads((root / "backend_v2/data/monster_roster.json").read_text())["monsters"]

# Percent per kill for each of the two ingredients, tier 1 to 5.
OWN = {1: 0.5, 2: 0.4, 3: 0.3, 4: 0.2, 5: 0.1}
# The same for one from the tier below. Bosses are few, so they keep the full tier 5 chance.
RARE = {tier: chance / 10 for tier, chance in OWN.items()}
CHEST = 10
ANIMALS = set("""bee bear_cub piglet mole elephant_calf duck lamb peacock bear mama_elephant
    papa_elephant deer wolf""".split())
# On no map of the live server on 30 December 2026.
UNPLACED = set("sirocco road_bowyer vampire_countess road_hexer tideclaw golem2 spire_drake".split())
HOMES = {key: pair.split() for key, pair in dict(
    # Tier 1
    sun_scarab="plated_scale bulwark_rim", opal_cobra="razor_fang serpent_rod",
    # Tier 2
    glass_stinger="piercing_horn brookglass_drop", dune_reaver="crescent_fang sunward_sigil",
    cinder_eye="prismatic_eye oath_ash", mire_harrower="chain_seed living_moss_clasp",
    slagback="stone_knuckle bulwark_rim", siltmaw="triple_barb cleaver_horn",
    crystal_crocodile="plated_scale longblade_spine", crystal_serpent="serpent_rod delver_crystal",
    sirocco="gale_feather stormglass_splinter",
    # Tier 3
    maw_of_dust="cleaver_horn giant_sinew", vesper_owl="gale_feather hollow_moon_sliver",
    golem1="stone_knuckle bulwark_rim", bilewraith="whisper_thread veilthread_knot",
    pyre_herald="oath_ash looped_focus", khepra="gilded_moth_wing sunward_sigil",
    knellwing="reaper_talon starling_pinfeather", road_knife="straight_guard thornsignet_briar",
    road_breaker="weighted_chain_link beast_hide", gloomfang="razor_fang nullstone_chip",
    road_bowyer="flexible_antler verdant_seed",
    # Tier 4
    cindermaw="crescent_fang embercoil_scale", road_warden="chain_seed straight_guard",
    aetherling="prismatic_eye stormglass_splinter", cloudhart="flexible_antler beast_hide",
    aurora_ray="gale_feather brookglass_drop", cinderclasp="plated_scale delver_crystal",
    gloamstalker="razor_fang veilthread_knot", vampire_countess="hollow_moon_sliver whisper_thread",
    road_hexer="serpent_rod looped_focus", tideclaw="triple_barb bulwark_rim",
    golem2="stone_knuckle nullstone_chip",
    # Tier 5
    giltwatch="weighted_chain_link straight_guard", golem3="bulwark_rim plated_scale",
    ice_queen="whisper_thread prismatic_eye", veilbloom="ironroot_knot verdant_seed",
    spire_drake="longblade_spine embercoil_scale").items()}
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
    ice_queen="crystal magic water undead sky eye", veilbloom="plant cave insect forest night",
    veyl="undead magic night metal human", azure_dragon="sky reptile wing big horn", orivane="crystal cave stone gold magic",
    black_dragon_brood_fire="fire reptile fang", black_dragon_brood_frost="water crystal reptile",
    black_dragon_brood_thunder="sky wing reptile").items()}


def row(item, chance, tier=None):
    return {"item": item, **({"tier": tier} if tier else {}), "chance": chance}


def share(items, hosts):
    """Spread the ingredients evenly. The hosts pick in turn, the best match first."""
    left, found = set(items), {host: [] for host in hosts}
    while left:
        for host in hosts:
            if left:
                best = max(sorted(left), key=lambda item: len(ITEMS[item] & MONSTERS[host]))
                found[host].append(best)
                left.remove(best)
    return found


def normal(tier):
    return [m for m, r in roster.items() if (r["tier"], r["rank"]) == (tier, "normal") and m not in ANIMALS]


assert set(ITEMS) == set(special), set(ITEMS) ^ set(special)
assert set(HOMES) == {m for tier in OWN for m in normal(tier)}
assert all(len(set(pair) & set(special)) == 2 for pair in HOMES.values())
extra = {}
for tier in OWN:
    placed = [m for m in normal(tier) if m not in UNPLACED]
    left = [item for item in special if not any(item in HOMES[m] for m in placed)]
    if tier < 5:
        hosts = [([m for m in normal(tier + 1) if m not in UNPLACED], RARE[tier])]
    else:
        hosts = [(["veyl", "azure_dragon", "orivane"], OWN[tier]), (normal(6), RARE[tier])]
    for group, chance in hosts:
        for monster, items in share(left, group).items():
            extra[monster] = [row(item, round(chance, 3), tier) for item in sorted(items, key=special.index)]
    print(f"tier {tier}: {36 - len(left)} from their own tier, {len(left)} only as rare finds")
tables = {}
for monster, info in roster.items():
    boss = info["rank"] == "boss"
    drops = [row("primordial_shard" if boss else "knowledge_essence", 100)]
    drops += [row(item, OWN[info["tier"]]) for item in HOMES.get(monster, [])]
    tables[monster] = {"gold": BOSS_GOLD.get(monster, 5), "items": drops + extra.get(monster, [])}
for tier in range(1, 7):
    found = [row("any_special", CHEST, 5)] * 2 if tier == 6 else [row("any_special", CHEST)]
    tables[f"chest_t{tier}"] = {"gold": 5, "gear": 100, "items": [row("knowledge_essence", 100), *found]}
(root / "backend_v2/data/monster_drops.json").write_text(json.dumps(tables, indent=2) + "\n")
for monster in [*HOMES, "veyl", "azure_dragon", "orivane"]:
    print(roster[monster]["tier"], monster, HOMES.get(monster, []), "| rare:", [r["item"] for r in extra.get(monster, [])])
