//! Shared combat queries and derived actor state.

use std::collections::BTreeMap;

use crate::events::Event;
use crate::game::combat::core::effects;
use crate::game::combat::state::effect::{EffectApply, EffectRemoval};
use crate::game::combat::state::hero as bridge;
use crate::sim::state::Sim;

/// Java `MovementDispatcher.activeCombat`: the actor is committed to a fight.
pub(crate) fn active_combat(sim: &Sim, id: i64) -> bool {
    sim.combat.actor(id).map_or_else(
        || {
            sim.heroes
                .get(&id)
                .is_some_and(|hero| hero.combat(sim.tick as i64) == 2)
        },
        |actor| sim.tick < actor.engaged_until && actor.aggressive,
    )
}

/// Add and remove carrier effects to match the hero's worn gear. The gear
/// catalog maps each item tier to its passive effect ids.
pub(crate) fn sync_carriers(sim: &mut Sim, id: i64) -> Vec<Event> {
    let catalog = sim.catalogs.combat.clone();
    let desired = sim
        .heroes
        .get(&id)
        .map(|hero| bridge::passives(hero, &sim.catalogs.items))
        .unwrap_or_default();
    let mut events = Vec::new();
    let existing: Vec<(u64, String, i32)> = sim
        .combat
        .actor(id)
        .map(|actor| {
            actor
                .effects
                .entries()
                .iter()
                .filter(|effect| {
                    catalog
                        .effect(&effect.effect_id)
                        .is_some_and(|definition| definition.carrier)
                })
                .map(|effect| (effect.id, effect.effect_id.clone(), effect.tier))
                .collect()
        })
        .unwrap_or_default();
    for (instance, key, tier) in existing {
        let keep = desired.get(&key).is_some_and(|wanted| *wanted == tier);
        if !keep {
            events.extend(effects::remove(
                &mut sim.combat,
                &catalog,
                id,
                instance,
                EffectRemoval::Unequipped,
            ));
        }
    }
    let present: BTreeMap<String, i32> = sim
        .combat
        .actor(id)
        .map(|actor| {
            actor
                .effects
                .entries()
                .iter()
                .filter(|effect| {
                    catalog
                        .effect(&effect.effect_id)
                        .is_some_and(|definition| definition.carrier)
                })
                .map(|effect| (effect.effect_id.clone(), effect.tier))
                .collect()
        })
        .unwrap_or_default();
    for (key, tier) in desired {
        if present.get(&key).is_some_and(|current| *current == tier) {
            continue;
        }
        let Some(definition) = catalog.effect(&key) else {
            eprintln!("[combat] hero {id} has missing passive {key}");
            continue;
        };
        let apply = EffectApply::from_definition(definition, id, id, tier, 1, 0, 0);
        if let Some(applied) = effects::apply(&mut sim.combat, &catalog, sim.tick, apply) {
            events.extend(applied.events);
        }
    }
    events
}
