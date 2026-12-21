use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::protocol::{MessageType, Writer};
use crate::sim::state::{ConnectionState, Sim};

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
    let message = if account_id > 0 {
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
    let mut response = Writer::new();
    response.write_u8(u8::from(account_id > 0));
    response.write_string(&message)?;
    response.write_u64(sim.tick);
    common::send(
        sim,
        conn,
        sequence,
        MessageType::LoginResponse,
        response.into_bytes(),
    );
    if account_id > 0
        && let Err(error) = common::roster(sim, conn, sequence, account_id, "Choose your character")
    {
        eprintln!("[session] roster for account {account_id}: {error:#}");
        sim.disconnect(conn);
    }
    Ok(Vec::new())
}
