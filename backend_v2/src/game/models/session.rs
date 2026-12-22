//! In-world player session state. A session survives a dropped socket when it
//! has a resume ticket, matching Java `MovementDispatcher.Session`.

use std::collections::HashSet;

use crate::ids::ConnId;

pub const DEFAULT_CHANNELS: [&str; 5] = ["local", "world", "trade", "whisper", "party"];

#[derive(Debug, Clone)]
pub struct Session {
    pub conn: ConnId,
    pub account_id: i64,
    pub username: String,
    pub character_id: i64,
    pub character_name: String,
    pub region: String,
    pub look: i32,
    /// Retry token issued by `SESSION_TICKET`. `None` disables resume.
    pub ticket: Option<[u8; 32]>,
    /// Tick at which a disconnected session retires. Zero means connected.
    pub expires: u64,
    pub transferring: bool,
    pub channels: HashSet<String>,
    pub ack: u16,
    pub rejected: bool,
    pub initial: bool,
    pub nearby: Vec<i64>,
    pub quest_stamp: String,
    pub bag_rev: i64,
    pub npc_packet: String,
    /// Tick before which auction history requests are ignored.
    pub next_history: u64,
}

impl Session {
    pub fn new(
        conn: ConnId,
        account_id: i64,
        username: String,
        character_id: i64,
        character_name: String,
        region: String,
        look: i32,
    ) -> Self {
        Self {
            conn,
            account_id,
            username,
            character_id,
            character_name,
            region,
            look,
            ticket: None,
            expires: 0,
            transferring: false,
            channels: DEFAULT_CHANNELS
                .iter()
                .map(|channel| (*channel).to_string())
                .collect(),
            ack: 0,
            rejected: false,
            initial: true,
            nearby: Vec::new(),
            quest_stamp: String::new(),
            bag_rev: -1,
            npc_packet: String::new(),
            next_history: 0,
        }
    }

    pub fn connected(&self) -> bool {
        self.expires == 0
    }

    pub fn accepts(&self, ticket: &[u8]) -> bool {
        let Some(candidate) = self.ticket.as_ref() else {
            return false;
        };
        if candidate.len() != ticket.len() {
            return false;
        }
        let mut difference = 0u8;
        for (left, right) in candidate.iter().zip(ticket) {
            difference |= left ^ right;
        }
        difference == 0
    }
}
