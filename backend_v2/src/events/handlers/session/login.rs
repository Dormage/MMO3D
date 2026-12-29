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
            register: false,
        })]);
    }
    let credentials = match sim.store.account_credentials(&username) {
        Ok(credentials) => credentials,
        Err(error) => {
            eprintln!("[session] reading account {username}: {error:#}");
            return Ok(vec![Event::Session(SessionEvent::LoginChecked {
                conn,
                sequence,
                username,
                account_id: -1,
                register: false,
            })]);
        }
    };
    let Some((account_id, stored)) = credentials else {
        return Ok(vec![Event::Session(SessionEvent::LoginChecked {
            conn,
            sequence,
            username,
            account_id: 0,
            register: false,
        })]);
    };
    let sender = sim.events.clone();
    let worker_sender = sender.clone();
    let worker_username = username.clone();
    let spawned = std::thread::Builder::new()
        .name("password-verify".to_string())
        .spawn(move || {
            let valid = crate::security::verify(&password, &stored);
            worker_sender.send(Event::Session(SessionEvent::LoginChecked {
                conn,
                sequence,
                username: worker_username,
                account_id: if valid { account_id } else { 0 },
                register: false,
            }));
        });
    if let Err(error) = spawned {
        eprintln!("[session] starting password verify: {error}");
        return Ok(vec![Event::Session(SessionEvent::LoginChecked {
            conn,
            sequence,
            username,
            account_id: -1,
            register: false,
        })]);
    }
    Ok(Vec::new())
}
