use crate::events::{CombatEvent, Event, MovementEvent};
use crate::game::models::movement::MovementOwner;
use crate::game::models::position::WorldPosition;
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
    let mut events = vec![Event::Movement(MovementEvent::MoveStarted {
        id,
        owner: MovementOwner::Manual,
    })];
    if let Some(actor) = actor {
        if let Some(action) = actor.action.as_ref()
            && now < action.commit_tick
        {
            events.push(Event::Combat(CombatEvent::ActionCancelled {
                actor: id,
                action_id: action.id,
            }));
        }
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
                combatant.heading = (
                    dx.clamp(i32::from(i16::MIN), i32::from(i16::MAX)) as i16,
                    dz.clamp(i32::from(i16::MIN), i32::from(i16::MAX)) as i16,
                );
                combatant.has_heading = dx != 0 || dz != 0;
            }
        }
    }
    Some(events)
}
