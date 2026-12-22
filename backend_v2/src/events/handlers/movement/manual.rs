use crate::events::{CombatEvent, Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::game::models::position::WorldPosition;
use crate::game::services::gathering;
use crate::game::services::world::WorldResult;
use crate::sim::state::Sim;

/// Start a manual move for a hero and cancel a windup that has not committed.
///
/// Returns `None` when the move is refused. A hero with an executing action
/// cannot move. A hero in a windup can move and loses that action.
pub(crate) fn begin(
    sim: &mut Sim,
    id: i64,
    destination: WorldPosition,
    tick: i64,
) -> Option<Vec<Event>> {
    let now = sim.tick;
    let actor = sim.combat.actor(id).cloned();
    if let Some(actor) = &actor {
        if actor.dead || actor.hp <= 0 {
            return None;
        }
        if actor
            .action
            .as_ref()
            .is_some_and(|action| now >= action.commit_tick)
        {
            return None;
        }
        if actor.rooted(&sim.catalogs.combat) {
            return None;
        }
    }
    let start = sim.world.snapshot(id).map(|snapshot| snapshot.position);
    if sim.world.move_to(id, destination, tick) != WorldResult::Accepted {
        return None;
    }
    gathering::release_work(sim, id);
    let mut events = vec![Event::Movement(MovementEvent::MoveStarted {
        id,
        owner: MovementOwner::Manual,
    })];
    if let Some(actor) = actor {
        let cancelled = actor
            .action
            .as_ref()
            .filter(|action| now < action.commit_tick)
            .map(|action| action.id);
        let moving = sim
            .world
            .snapshot(id)
            .is_some_and(|snapshot| snapshot.moving);
        if let Some(combatant) = sim.combat.actor_mut(id) {
            combatant.manual = true;
            combatant.pending_skill = None;
            if moving && let Some(start) = start {
                let dx = destination.x - start.x;
                let dz = destination.y - start.y;
                combatant.heading = (dx, dz);
                combatant.has_heading = dx != 0 || dz != 0;
                combatant.heading_tick = tick;
            }
        }
        if let Some(action_id) = cancelled {
            events.extend(crate::events::handlers::dispatch_immediate(
                sim,
                Event::Combat(CombatEvent::ActionCancelled {
                    actor: id,
                    action_id,
                }),
                |_| false,
            ));
        }
    }
    Some(events)
}
