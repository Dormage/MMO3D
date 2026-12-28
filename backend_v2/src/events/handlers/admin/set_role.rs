use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::protocol::messages::social_update::SocialUpdate;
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
        Ok(Some(name)) => {
            let gm = role == GM;
            for session in sim.sessions.values() {
                if session.account_id == account {
                    sim.send(session.conn, session.ack, &SocialUpdate::Account { gm });
                }
            }
            Ok(json!({
                "ok": true,
                "message": if gm {
                    format!("{name} is now a game master: free camera, key walking, and no gear loss on death.")
                } else {
                    format!("{name} is now a normal player.")
                },
            }))
        }
        Ok(None) => Err(AdminFailure::invalid("Unknown account or role.")),
        Err(error) => {
            eprintln!("[admin] setting a role: {error:#}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
