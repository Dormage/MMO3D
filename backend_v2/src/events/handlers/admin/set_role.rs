use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::sim::state::Sim;
use crate::storage::store::GM;

/// Roles are read from the database when they matter, so a change applies at
/// once, also to players who are online.
pub(super) fn handle(
    sim: &mut Sim,
    account: i64,
    role: String,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let result = match sim.store.set_role(account, &role) {
        Ok(Some(name)) => Ok(json!({
            "ok": true,
            "message": if role == GM {
                format!("{name} is now a game master and keeps all gear on death.")
            } else {
                format!("{name} is now a normal player.")
            },
        })),
        Ok(None) => Err(AdminFailure::invalid("Unknown account or role.")),
        Err(error) => {
            eprintln!("[admin] setting a role: {error:#}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
