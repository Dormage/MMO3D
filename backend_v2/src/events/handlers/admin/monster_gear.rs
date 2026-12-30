//! Monster gear page reads and writes.

use anyhow::Result;

use crate::content::ContentError;
use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::game::services::monster_gear::{self, DropsDraft, MonsterDraft};
use crate::sim::state::Sim;

pub(super) fn view(sim: &mut Sim, reply: AdminReply) -> Result<Vec<Event>> {
    let _ = reply.send(Ok(monster_gear::view(sim)));
    Ok(Vec::new())
}

pub(super) fn save(sim: &mut Sim, draft: MonsterDraft, reply: AdminReply) -> Result<Vec<Event>> {
    let _ = reply.send(monster_gear::save(sim, draft).map_err(failure));
    Ok(Vec::new())
}

pub(super) fn drops(sim: &mut Sim, reply: AdminReply) -> Result<Vec<Event>> {
    let _ = reply.send(Ok(monster_gear::drops(sim)));
    Ok(Vec::new())
}

pub(super) fn save_drops(
    sim: &mut Sim,
    draft: DropsDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let _ = reply.send(monster_gear::save_drops(sim, draft).map_err(failure));
    Ok(Vec::new())
}

fn failure(error: ContentError) -> AdminFailure {
    match error {
        ContentError::Invalid(message) => AdminFailure::invalid(message),
        error => {
            eprintln!("[admin] saving a monster: {error}");
            AdminFailure::internal("dashboard request failed")
        }
    }
}
