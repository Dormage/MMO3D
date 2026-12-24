use anyhow::Result;

use crate::events::{CombatEvent, Event};
use crate::game::combat::state::effect::EffectApply;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    id: i64,
    target: Option<Point>,
    metres: f64,
    heading: (i32, i32),
    effect: Option<(String, i32)>,
) -> Result<Vec<Event>> {
    let rooted = sim
        .combat
        .actor(id)
        .is_some_and(|actor| actor.rooted(&sim.catalogs.combat));
    if rooted || !sim.world.dash(id, target, metres, heading) {
        return Ok(Vec::new());
    }
    if let Some(snapshot) = sim.world.snapshot(id)
        && let Some(actor) = sim.combat.actor_mut(id)
    {
        actor.point = Some(snapshot.position);
        actor.region = Some(snapshot.region);
    }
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
