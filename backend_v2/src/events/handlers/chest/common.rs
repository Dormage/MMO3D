use crate::game::combat::core::actions;
use crate::protocol::messages::chest_update::ChestUpdate;
use crate::sim::state::Sim;

/// Metres between a hero and the edge of a chest when it opens. The client uses
/// the same reach in scripts/treasure_chest.gd.
pub(crate) const REACH: f64 = 1.4;

/// Extra room while looting, so a nudge does not interrupt it.
const SLACK: f64 = 1.0;

pub(super) fn in_reach(sim: &Sim, hero: i64, chest: i64) -> bool {
    actions::target_in_range(sim, hero, chest, REACH + SLACK)
}

pub(super) fn send(sim: &Sim, hero: i64, message: &ChestUpdate) {
    if let Some(session) = sim.session_for_character(hero)
        && session.expires == 0
    {
        sim.send(session.conn, session.ack, message);
    }
}
