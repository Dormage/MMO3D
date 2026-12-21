use anyhow::Result;

use crate::events::{AbilityAction, AbilityEvent, CombatEvent, Event};
use crate::game::combat::state::action::ActionSource;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    slot: u8,
    dx: i16,
    dz: i16,
    target: Option<i32>,
) -> Result<Vec<Event>> {
    let Some(actor) = common::begin(sim, conn, sequence) else {
        return Ok(Vec::new());
    };
    if common::defeated(sim, actor.id) {
        return Ok(Vec::new());
    }
    if let Some(hero) = sim.heroes.get_mut(&actor.id)
        && !hero.has_heading
    {
        hero.dx = i32::from(dx);
        hero.dz = i32::from(dz);
    }
    let key = sim
        .heroes
        .get(&actor.id)
        .map(|hero| hero.action(usize::from(slot), &sim.catalogs.items))
        .unwrap_or_default();
    let action = AbilityAction {
        action_id: 0,
        conn: Some(conn),
        sequence,
        actor: actor.id,
        region: actor.region,
        slot,
        target,
        source: ActionSource::Equipment { slot },
        phase: None,
    };
    if let Some(event) = AbilityEvent::for_key(&key, action) {
        return Ok(vec![Event::Ability(event)]);
    }
    Ok(vec![Event::Combat(CombatEvent::AbilityUnavailable {
        conn,
        slot,
        target,
    })])
}
