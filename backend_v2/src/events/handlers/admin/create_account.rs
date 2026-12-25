use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    username: String,
    password: String,
    character_name: Option<String>,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome =
        sim.store
            .create_admin_account(&username, Some(&password), character_name.as_deref());
    let result = match outcome {
        Ok(id) if id > 0 => Ok(json!({
            "ok": true,
            "message": format!("Test account #{id} created."),
        })),
        Ok(_) => Err(AdminFailure::invalid(
            "Account could not be created. Check its name, password and whether the name is already in use.",
        )),
        Err(error) => {
            eprintln!("[admin] creating account: {error:#}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
