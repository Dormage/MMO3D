use anyhow::Result;

use crate::events::Event;
use crate::ids::ConnId;
use crate::sim::state::{ConnectionState, Sim};

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    name: String,
    region_code: u8,
    look: i32,
    trailing: bool,
) -> Result<Vec<Event>> {
    if common::ignore_transferring(sim, conn) {
        return Ok(Vec::new());
    }
    let account_id = match sim.connections.get(&conn) {
        Some(info)
            if info.state == ConnectionState::Authenticated
                && !sim.sessions.contains_key(&conn) =>
        {
            info.account_id
        }
        _ => {
            sim.disconnect(conn);
            return Ok(Vec::new());
        }
    };
    let region = crate::content::regions::name(region_code);
    let created = if trailing {
        false
    } else {
        match sim.store.create(account_id, &name, region, look) {
            Ok(created) => created,
            Err(error) => {
                eprintln!("[session] creating character {name}: {error:#}");
                sim.disconnect(conn);
                return Ok(Vec::new());
            }
        }
    };
    let message = if created {
        "Character created"
    } else if !matches!(region, "town" | "desert") {
        "Choose Greenmarch or Ashkari Bazaar."
    } else {
        "Choose another name. Each account can have up to 8 characters."
    };
    if let Err(error) = common::roster(sim, conn, sequence, account_id, message) {
        eprintln!("[session] roster for account {account_id}: {error:#}");
        sim.disconnect(conn);
    }
    Ok(Vec::new())
}
