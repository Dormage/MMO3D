use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::game::models::inventory::Bag;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

/// Sign a bot in by key. From here on it is an ordinary account: it gets the
/// roster, enters the world and plays by the same rules as everyone else.
pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    key: String,
    username: String,
    look: i32,
) -> Result<Vec<Event>> {
    let local = sim.connections.get(&conn).is_some_and(|info| info.local);
    let known = sim.bot_key.as_ref().is_some_and(|expected| {
        crate::security::constant_time_equals(expected.as_bytes(), key.as_bytes())
    });
    if !local || !known {
        sim.disconnect(conn);
        return Ok(Vec::new());
    }
    if common::ignore_transferring(sim, conn) || !common::admit_credentials(sim, conn) {
        return Ok(Vec::new());
    }
    let account_id = sim
        .store
        .bot_start(&username)
        .and_then(|(gold, kind)| {
            let bag = Bag::bot(gold, &kind, &sim.catalogs.items).map_err(anyhow::Error::msg)?;
            Ok(serde_json::to_string(&bag)?)
        })
        .and_then(|bag| sim.store.bot_account(&username, look, &bag))
        .unwrap_or_else(|error| {
            eprintln!("[session] bot account {username}: {error:#}");
            -1
        });
    Ok(vec![Event::Session(SessionEvent::LoginChecked {
        conn,
        sequence,
        username,
        account_id,
        register: true,
    })])
}
