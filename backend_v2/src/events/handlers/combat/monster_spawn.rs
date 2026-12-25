//! Create a combat actor for a population spawn.

use anyhow::Result;

use crate::events::Event;
use crate::game::combat::core::actions;
use crate::game::combat::monsters;
use crate::game::combat::state::actor::Combatant;
use crate::game::models::movement::MovementState;
use crate::sim::state::Sim;

#[allow(clippy::too_many_arguments)]
pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    species: String,
    region: String,
    point: crate::game::models::nav::Point,
    aggro: f64,
    leash: f64,
    wander: f64,
    arena_match: Option<i64>,
) -> Result<Vec<Event>> {
    let Some(definition) = sim.catalogs.combat.monster(&species).cloned() else {
        eprintln!("[combat] spawn references unknown species {species}");
        return Ok(Vec::new());
    };
    let mut actor = Combatant::from_monster(id, &definition, Some(point));
    actor.region = Some(region);
    actor.home = Some(point);
    actor.leash = leash;
    actor.wander = wander;
    actor.aggro_radius = aggro;
    actor.arena_match = arena_match;
    let speed = monsters::get(&species).map_or(2, |behavior| behavior.move_speed());
    actor.movement = MovementState::new(point, speed).ok();
    sim.combat.insert_actor(actor);
    let idle = sim.tick + 50 + id.unsigned_abs() % 250;
    super::monster_decide_due::set_wander_due(sim, id, idle);
    let mut events = actions::schedule_monster_spawn(sim, id);
    let delay = 1 + id.unsigned_abs() % 20;
    events.push(super::monster_decide_due::wake(sim, id, delay));
    Ok(events)
}
