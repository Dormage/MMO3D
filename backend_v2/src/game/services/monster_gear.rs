//! Dashboard view and live updates of monster gear, health and assignments.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use serde::Deserialize;
use serde_json::{Value, json};

use crate::content::combat::{CombatCatalog, MonsterDef, tier_of};
use crate::content::drops::{ANY_SPECIAL, DropTable};
use crate::content::roster::{self, Rank, Roster, RosterRow};
use crate::content::{Catalogs, ContentError};
use crate::game::combat::core::stats::Stat;
use crate::game::combat::state::actor::Combatant;
use crate::game::services::{population, survival};
use crate::sim::state::Sim;

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct MonsterDraft {
    pub revision: u64,
    pub species: String,
    /// Only compute the stats; save nothing.
    #[serde(default)]
    pub preview: bool,
    pub row: RosterRow,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DropsDraft {
    pub revision: u64,
    pub species: String,
    pub table: DropTable,
}

/// What every monster and chest drops, and what can be chosen.
pub fn drops(sim: &Sim) -> Value {
    let (items, monsters) = (&sim.catalogs.items, &sim.catalogs.monsters);
    let row = |key: &str, special: bool| {
        json!({
            "key": key,
            "special": special,
            "tier": if special { 0 } else { items.grade(key) },
            "gear": items.made_with(key),
        })
    };
    let materials = items.materials().keys();
    let choices: Vec<Value> = std::iter::once(row(ANY_SPECIAL, true))
        .chain(items.specials().iter().map(|key| row(key, true)))
        .chain(
            materials
                .filter(|key| !items.is_special(key) && !items.rules(key).contraband)
                .map(|key| row(key, false)),
        )
        .collect();
    let species = sim.catalogs.combat.roster().monsters().keys();
    let tables: BTreeMap<&str, DropTable> = species
        .map(String::as_str)
        .chain(population::CHESTS)
        .map(|species| (species, monsters.drops().table(species)))
        .collect();
    json!({
        "revision": monsters.drops().revision(),
        "items": choices,
        "chests": population::CHESTS,
        "tables": tables,
    })
}

/// Save one table. The next kill uses it.
pub fn save_drops(sim: &mut Sim, draft: DropsDraft) -> Result<Value, ContentError> {
    let species = draft.species.as_str();
    let chest = population::CHESTS.contains(&species);
    if !chest && sim.catalogs.combat.roster().row(species).is_none() {
        return ContentError::invalid("Unknown monster.");
    }
    let current = sim.catalogs.monsters.drops();
    if draft.revision != current.revision() {
        return ContentError::invalid("Drops changed in another window. Reload this page.");
    }
    draft
        .table
        .check(chest, &sim.catalogs.items)
        .map_err(ContentError::Invalid)?;
    let next = current.with_saved(species, draft.table)?;
    sim.catalogs = Arc::new(Catalogs {
        combat: sim.catalogs.combat.clone(),
        items: sim.catalogs.items.clone(),
        monsters: Arc::new(sim.catalogs.monsters.with_drops(next)),
        quests: sim.catalogs.quests.clone(),
    });
    Ok(drops(sim))
}

/// Everything the monster gear page needs.
pub fn view(sim: &Sim) -> Value {
    let combat = &sim.catalogs.combat;
    let roster = combat.roster();
    let mut live: BTreeMap<&str, usize> = BTreeMap::new();
    for actor in sim.combat.actors.values() {
        if let Some(species) = actor.species()
            && !actor.dead
        {
            *live.entry(species).or_default() += 1;
        }
    }
    let placed = sim.monsters.placements();
    // Maps where a species never attacks first.
    let mut calm: BTreeMap<&str, Vec<&str>> = BTreeMap::new();
    for region in placed
        .values()
        .flat_map(BTreeMap::keys)
        .collect::<BTreeSet<_>>()
    {
        for species in sim.monsters.calm(region).map_or(Vec::new(), |(_, all)| all) {
            calm.entry(species).or_default().push(region);
        }
    }
    let monsters: Vec<Value> = roster
        .monsters()
        .iter()
        .filter_map(|(species, row)| {
            let definition = combat.monster(species)?;
            Some(json!({
                "species": species,
                "name": definition.name,
                "row": row,
                "stats": stats(sim, definition, row),
                "natural": natural(sim, species),
                "live": live.get(species.as_str()).copied().unwrap_or(0),
                "placed": placed.get(species).cloned().unwrap_or_default(),
                "calm": calm.get(species.as_str()).cloned().unwrap_or_default(),
                "survival": survival::ROSTER.contains(&species.as_str()),
                "passive": population::PASSIVE.contains(&species.as_str()),
            }))
        })
        .collect();
    json!({
        "revision": roster.revision(),
        "maps": roster.maps(),
        "slots": roster::GEAR_SLOTS,
        "monsters": monsters,
    })
}

fn natural(sim: &Sim, species: &str) -> Value {
    roster::natural(&sim.catalogs.monsters, species).map_or(Value::Null, |(name, item)| {
        json!({
            "name": item.name,
            "tier": tier_of(name),
            "nova": item.nova_radius.unwrap_or(0) > 0,
            "ward": item.ward_ms.unwrap_or(0) > 0,
            "prison": item.bone_prison_ms.unwrap_or(0) > 0,
        })
    })
}

fn stats(sim: &Sim, definition: &MonsterDef, row: &RosterRow) -> Value {
    let combat = &sim.catalogs.combat;
    let ability = |key: &str| {
        combat.ability(key).map_or(Value::Null, |ability| {
            let mut power = f64::from(ability.base_power)
                + f64::from(definition.attack) * ability.attack_power_multiplier
                + f64::from(definition.skill_power) * ability.skill_power_multiplier;
            if key == definition.basic_key() && definition.basic.is_empty() {
                let base = if definition.innate_power > 0 {
                    definition.innate_power
                } else {
                    ability.base_power
                };
                power = f64::from(base + definition.attack.max(definition.skill_power));
            }
            json!({
                "name": ability.name,
                "power": power.round(),
                "cooldownMs": ability.cooldown_ms,
            })
        })
    };
    json!({
        "health": definition.health,
        "attack": definition.attack,
        "defense": definition.defense,
        "skillPower": definition.skill_power,
        "combatSpeed": definition.combat_speed,
        "cooldownReduction": definition.cooldown_reduction,
        "moveBonus": definition.move_bonus,
        "reach": definition.reach,
        "intervalMs": definition.interval_ms,
        "novaPower": definition.nova_power,
        "basic": ability(definition.basic_key()),
        "skills": definition.skills.iter().map(|key| ability(key)).collect::<Vec<_>>(),
        "gear": roster::gear_stats(&row.gear, &sim.catalogs.items),
    })
}

/// Preview or save one monster. A save changes living monsters at once.
pub fn save(sim: &mut Sim, draft: MonsterDraft) -> Result<Value, ContentError> {
    let combat = sim.catalogs.combat.clone();
    let roster = combat.roster();
    let species = draft.species.as_str();
    let (Some(base), Some(current)) = (combat.monster(species), roster.row(species)) else {
        return ContentError::invalid("Unknown monster.");
    };
    if draft.revision != roster.revision() {
        return ContentError::invalid("Monsters changed in another window. Reload this page.");
    }
    let mut row = draft.row;
    row.rank = current.rank;
    // Keep slot order stable so saved files stay easy to compare.
    row.gear.sort_by(|left, _, right, _| {
        let index = |slot: &str| roster::GEAR_SLOTS.iter().position(|name| *name == slot);
        index(left).cmp(&index(right))
    });
    roster.check(&row).map_err(ContentError::Invalid)?;
    let definition = roster::derive(
        base,
        row.health,
        &row.gear,
        &sim.catalogs.monsters,
        &sim.catalogs.items,
        combat.abilities(),
    )
    .map_err(ContentError::Invalid)?;
    if draft.preview {
        return Ok(json!({"stats": stats(sim, &definition, &row)}));
    }
    let next = roster.with_saved(species, row)?;
    install(sim, next)?;
    Ok(view(sim))
}

/// Rebuild every row, for example after an item's stats were edited.
pub fn rebuild(sim: &mut Sim) -> Result<(), ContentError> {
    install(sim, sim.catalogs.combat.roster().clone())
}

fn install(sim: &mut Sim, roster: Roster) -> Result<(), ContentError> {
    let combat =
        sim.catalogs
            .combat
            .with_roster(roster, &sim.catalogs.monsters, &sim.catalogs.items)?;
    let combat: Arc<CombatCatalog> = Arc::new(combat);
    for actor in sim.combat.actors.values_mut() {
        if let Some(definition) = actor.species().and_then(|species| combat.monster(species)) {
            refresh(actor, definition);
        }
    }
    sim.catalogs = Arc::new(Catalogs {
        combat,
        items: sim.catalogs.items.clone(),
        monsters: sim.catalogs.monsters.clone(),
        quests: sim.catalogs.quests.clone(),
    });
    Ok(())
}

/// Give a living monster its new base stats and keep its share of health.
fn refresh(actor: &mut Combatant, definition: &MonsterDef) {
    let fresh = Combatant::from_monster(actor.id, definition, actor.point);
    for stat in [
        Stat::MaxHp,
        Stat::AttackPower,
        Stat::Defense,
        Stat::SkillPower,
        Stat::CombatSpeed,
        Stat::CooldownReduction,
        Stat::MoveSpeed,
        Stat::BaseRegen,
    ] {
        actor.stats.set_base(stat, fresh.stats.get_base(stat));
    }
    actor.abilities = fresh.abilities;
    if fresh.original_max_hp != actor.original_max_hp {
        let old = i64::from(actor.original_max_hp.max(1));
        let hp = i64::from(actor.hp) * i64::from(fresh.original_max_hp) / old;
        if actor.hp > 0 {
            actor.hp = (hp as i32).clamp(1, fresh.original_max_hp);
        }
        actor.original_max_hp = fresh.original_max_hp;
    }
}

/// Map and tier labels used by the spawn point picker.
pub fn labels(sim: &Sim) -> Value {
    let roster = sim.catalogs.combat.roster();
    let rows: BTreeMap<&String, Value> = roster
        .monsters()
        .iter()
        .map(|(species, row)| {
            let map = roster.maps().get(&row.map);
            (
                species,
                json!({
                    "map": row.map,
                    "mapName": map.map_or(row.map.as_str(), |map| map.name.as_str()),
                    "tier": row.tier,
                    "boss": row.rank == Rank::Boss,
                }),
            )
        })
        .collect();
    json!({"maps": roster.maps(), "monsters": rows})
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::events::handlers::combat::tests::sim;
    use crate::game::models::nav::Point;
    use std::path::Path;

    #[test]
    fn saved_drops_are_used_and_stay_on_disk() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("monster_drops.json");
        let mut sim = sim();
        let shipped = roster::default_path(&Path::new(env!("CARGO_MANIFEST_DIR")).join("data"));
        install(&mut sim, Roster::load(shipped).unwrap()).unwrap();
        let monsters = &sim.catalogs.monsters;
        let monsters = monsters.with_drops(monsters.drops().moved(path));
        sim.catalogs = Arc::new(Catalogs {
            combat: sim.catalogs.combat.clone(),
            items: sim.catalogs.items.clone(),
            monsters: Arc::new(monsters),
            quests: sim.catalogs.quests.clone(),
        });
        let draft = |species: &str, revision, gold| DropsDraft {
            revision,
            species: species.to_string(),
            table: DropTable {
                gold,
                gear: None,
                items: Vec::new(),
            },
        };
        assert!(save_drops(&mut sim, draft("nobody", 1, 3)).is_err());
        assert!(save_drops(&mut sim, draft("chest_t1", 1, 3)).is_err());
        let view = save_drops(&mut sim, draft("bear", 1, 77)).unwrap();
        assert_eq!(
            (&view["tables"]["bear"]["gold"], &view["revision"]),
            (&json!(77), &json!(2))
        );
        assert!(save_drops(&mut sim, draft("bear", 1, 78)).is_err());
        let read = crate::content::drops::Drops::load(directory.path()).unwrap();
        assert_eq!(
            read.table("bear"),
            sim.catalogs.monsters.drops().table("bear")
        );
        assert_eq!(
            read.table("wolf"),
            sim.catalogs.monsters.drops().table("wolf")
        );
    }

    #[test]
    fn saving_changes_living_monsters_and_keeps_their_share_of_health() {
        let directory = tempfile::tempdir().unwrap();
        let shipped = roster::default_path(&Path::new(env!("CARGO_MANIFEST_DIR")).join("data"));
        let path = directory.path().join("monster_roster.json");
        std::fs::copy(shipped, &path).unwrap();
        let mut sim = sim();
        install(&mut sim, Roster::load(path.clone()).unwrap()).unwrap();
        let definition = sim.catalogs.combat.monster("kharoz").unwrap().clone();
        let mut actor = Combatant::from_monster(77, &definition, Some(Point::new(0, 0, 0)));
        actor.hp = definition.health / 2;
        sim.combat.actors.insert(77, actor);

        let before = std::fs::read_to_string(&path).unwrap();
        let mut row = sim.catalogs.combat.roster().row("kharoz").unwrap().clone();
        row.health = definition.health * 2;
        row.gear.insert("main_hand".into(), "mace_t6".into());
        let draft = |revision, preview| MonsterDraft {
            revision,
            species: "kharoz".into(),
            preview,
            row: row.clone(),
        };
        let revision = sim.catalogs.combat.roster().revision();
        let preview = save(&mut sim, draft(revision, true)).unwrap();
        assert_eq!(preview["stats"]["health"], definition.health * 2);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), before);
        assert_eq!(sim.combat.actor(77).unwrap().hp, definition.health / 2);

        save(&mut sim, draft(revision, false)).unwrap();
        let actor = sim.combat.actor(77).unwrap();
        assert_eq!(actor.max_hp(), definition.health * 2);
        assert_eq!(actor.hp, definition.health / 2 * 2);
        assert!(actor.attack_power() > definition.attack);
        let saved = Roster::load(path).unwrap();
        assert_eq!(saved.row("kharoz").unwrap().health, definition.health * 2);

        // A second window still holding the old revision cannot overwrite it.
        assert!(save(&mut sim, draft(revision, false)).is_err());
    }
}
