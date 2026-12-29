use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    username: String,
    password: String,
    creator: bool,
) -> Result<Vec<Event>> {
    if common::ignore_transferring(sim, conn) {
        return Ok(Vec::new());
    }
    if common::outdated(sim, conn, sequence) {
        return Ok(Vec::new());
    }
    if !common::admit_credentials(sim, conn) {
        return Ok(Vec::new());
    }
    if !common::valid_credentials(&username, &password) {
        return Ok(vec![Event::Session(SessionEvent::LoginChecked {
            conn,
            sequence,
            username,
            account_id: 0,
            register: true,
        })]);
    }
    let sender = sim.events.clone();
    let worker_sender = sender.clone();
    let worker_username = username.clone();
    let spawned = std::thread::Builder::new()
        .name("password-hash".to_string())
        .spawn(move || match crate::security::hash(&password) {
            Ok(password_hash) => worker_sender.send(Event::Session(SessionEvent::RegisterHashed {
                conn,
                sequence,
                username: worker_username,
                password_hash,
                creator,
            })),
            Err(error) => {
                eprintln!("[session] hashing a registration password: {error:#}");
                worker_sender.send(Event::Session(SessionEvent::LoginChecked {
                    conn,
                    sequence,
                    username: worker_username,
                    account_id: -1,
                    register: true,
                }));
            }
        });
    if let Err(error) = spawned {
        eprintln!("[session] starting password hash: {error}");
        return Ok(vec![Event::Session(SessionEvent::LoginChecked {
            conn,
            sequence,
            username,
            account_id: -1,
            register: true,
        })]);
    }
    Ok(Vec::new())
}
