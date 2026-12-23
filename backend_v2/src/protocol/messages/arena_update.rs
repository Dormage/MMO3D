//! `ARENA_UPDATE`: ranked arena lists, invites, match state, and notices.

use serde::Serialize;

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::store::Ranking;

use super::{NetEncodable, write_json};

#[derive(Debug, Serialize)]
pub struct ArenaPlayer {
    pub id: i64,
    pub name: String,
}

#[derive(Debug, Serialize)]
pub struct ArenaMatchView {
    pub id: i64,
    pub title: String,
}

#[derive(Debug, Serialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum ArenaUpdate {
    Invite {
        id: i64,
        name: String,
        until: u64,
    },
    List {
        players: Vec<ArenaPlayer>,
        matches: Vec<ArenaMatchView>,
        ranking: Vec<Ranking>,
    },
    Expired {
        id: i64,
    },
    Return {
        text: String,
    },
    Enter {
        title: String,
        start: u64,
        end: u64,
        watch: bool,
        a: i64,
        b: i64,
    },
    Notice {
        text: String,
    },
}

impl NetEncodable for ArenaUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::ArenaUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_json(out, self)
    }
}
