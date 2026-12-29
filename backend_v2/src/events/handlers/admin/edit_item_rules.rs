use anyhow::Result;
use serde_json::json;

use crate::content::ContentError;
use crate::content::items::ItemRules;
use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::sim::state::Sim;

/// The next tick frame tells every client that knows about rules.
pub(super) fn handle(
    sim: &mut Sim,
    key: String,
    rules: ItemRules,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let result = match sim.catalogs.items.edit_rules(&key, rules) {
        Ok(()) => Ok(json!({"ok": true, "message": "Saved. It applies right away."})),
        Err(ContentError::Invalid(message)) => Err(AdminFailure::invalid(message)),
        Err(error) => {
            eprintln!("[admin] saving item rules: {error}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
