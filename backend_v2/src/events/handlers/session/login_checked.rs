use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::protocol::messages::login_response::LoginResponse;
use crate::sim::state::{ConnectionState, Sim};
use crate::storage::suspend::ACCOUNT_SUSPENDED;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    username: String,
    account_id: i64,
    register: bool,
) -> Result<Vec<Event>> {
    if !sim.pending_logins.remove(&conn) {
        return Ok(Vec::new());
    }
    let suspended = account_id > 0
        && sim.store.account_suspended(account_id).unwrap_or_else(|error| {
            eprintln!("[session] reading account {account_id}: {error:#}");
            false
        });
    let account_id = if suspended { 0 } else { account_id };
    let message = if suspended {
        ACCOUNT_SUSPENDED.to_string()
    } else if account_id > 0 {
        format!("Welcome, {username}")
    } else if account_id < 0 {
        "Login service unavailable.".to_string()
    } else if register {
        "Name taken or invalid. Use 3–24 letters, numbers or underscores and a password."
            .to_string()
    } else {
        "Invalid username or password.".to_string()
    };
    if account_id > 0 {
        let Some(info) = sim.connections.get_mut(&conn) else {
            return Ok(Vec::new());
        };
        info.account_id = account_id;
        info.username = username;
        info.state = ConnectionState::Authenticated;
    }
    let response = LoginResponse {
        success: account_id > 0,
        message,
        tick: sim.tick,
    };
    sim.send(conn, sequence, &response);
    if account_id > 0
        && let Err(error) = common::roster(sim, conn, sequence, account_id, "Choose your character")
    {
        eprintln!("[session] roster for account {account_id}: {error:#}");
        sim.disconnect(conn);
    }
    Ok(Vec::new())
}
