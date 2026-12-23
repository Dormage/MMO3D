//! `NPC_LAYOUT`: the current editable NPC placement for one region.

use serde::Serialize;

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, json_bytes};

#[derive(Debug, Clone, Serialize)]
pub struct NpcActor {
    pub id: i32,
    pub key: String,
    pub pos: [i32; 3],
    pub yaw: i64,
    pub approach: [i32; 3],
}

#[derive(Debug, Clone, Serialize)]
pub struct NpcLayoutMessage<'a> {
    pub region: &'a str,
    pub actors: &'a [NpcActor],
}

impl NetEncodable for NpcLayoutMessage<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::NpcLayout
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        json_bytes(self)
    }
}
