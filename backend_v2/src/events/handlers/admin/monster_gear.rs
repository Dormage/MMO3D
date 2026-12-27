//! Monster gear page reads and writes.

use anyhow::Result;

use crate::content::ContentError;
use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::game::services::monster_gear::{self, MonsterDraft};
use crate::sim::state::Sim;

pub(super) fn view(sim: &mut Sim, reply: AdminReply) -> Result<Vec<Event>> {
    let _ = reply.send(Ok(monster_gear::view(sim)));
    Ok(Vec::new())
}

pub(super) fn save(sim: &mut Sim, draft: MonsterDraft, reply: AdminReply) -> Result<Vec<Event>> {
    let result = monster_gear::save(sim, draft).map_err(|error| match error {
        ContentError::Invalid(message) => AdminFailure::invalid(message),
        error => {
            eprintln!("[admin] saving monster gear: {error}");
            AdminFailure::internal("dashboard request failed")
        }
    });
    let _ = reply.send(result);
    Ok(Vec::new())
}
