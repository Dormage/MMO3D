use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::combat::core::travel;
use crate::game::combat::state::effect::EffectApply;
use crate::game::services::travel as step;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    tiles: i32,
    effect: Option<(String, i32)>,
) -> Result<Vec<Event>> {
    if tiles <= 0 || !super::dash_requested::alive(sim, id) {
        return Ok(Vec::new());
    }
    if sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.has_tag(&sim.catalogs.combat, "root"))
    {
        return Ok(Vec::new());
    }
    let Some(state) = travel::position_state(&sim.combat, &sim.world, id) else {
        return Ok(Vec::new());
    };
    let direction = state.last_direction;
    if direction == (0, 0) {
        return Ok(Vec::new());
    }
    let path = {
        let Some(region) = state.region.as_deref() else {
            return Ok(Vec::new());
        };
        let Some(map) = sim.world.map(region) else {
            return Ok(Vec::new());
        };
        let occupied = travel::occupied_tiles(&sim.combat, &sim.world, id, None);
        step::step_points(map, state.position, direction, tiles, |point| {
            occupied.contains(&step::tile_key(*point))
        })
    };
    let Some(destination) = path.last().copied() else {
        return Ok(Vec::new());
    };
    if !sim
        .world
        .teleport_point(id, destination, sim.tick as i64)
    {
        return Ok(Vec::new());
    }
    super::dash_requested::sync_actor(sim, id);
    let mut events = vec![Event::Combat(CombatEvent::ActorMoved { actor: id })];
    if let Some((effect_id, tier)) = effect
        && let Some(definition) = sim.catalogs.combat.effect(&effect_id)
    {
        events.push(Event::Combat(CombatEvent::EffectApplyRequested {
            apply: EffectApply::from_definition(definition, id, id, tier, 1),
        }));
    }
    Ok(events)
}
