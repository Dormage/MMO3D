use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::ids::ConnId;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    username: String,
    password_hash: String,
    creator: bool,
) -> Result<Vec<Event>> {
    let account_id = match sim
        .store
        .register_account_hash(&username, &password_hash, creator)
    {
        Ok(account_id) => account_id,
        Err(error) => {
            eprintln!("[session] registering account {username}: {error:#}");
            -1
        }
    };
    Ok(vec![Event::Session(SessionEvent::LoginChecked {
        conn,
        sequence,
        username,
        account_id,
        register: true,
    })])
}
