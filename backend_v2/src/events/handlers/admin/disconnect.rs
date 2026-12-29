use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::handlers::session::sign_out;
use crate::sim::state::Sim;

/// Take a character out of the world, also when its connection is dead.
pub(super) fn handle(sim: &mut Sim, character: i64, reply: AdminReply) -> Result<Vec<Event>> {
    let Some((conn, name)) = sim
        .session_for_character(character)
        .map(|session| (session.conn, session.character_name.clone()))
    else {
        let _ = reply.send(Err(AdminFailure::invalid("This player is not online.")));
        return Ok(Vec::new());
    };
    let events = sign_out::handle(sim, conn)?;
    let _ = reply.send(Ok(json!({
        "ok": true,
        "message": format!("{name} was kicked. They can sign in again."),
    })));
    Ok(events)
}
