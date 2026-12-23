//! `QUEST_UPDATE`: quest definitions, available quests, and progress.

use serde_json::Value;

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, json_bytes};

#[derive(Debug, Clone)]
pub struct QuestUpdate {
    pub value: Value,
}

impl NetEncodable for QuestUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::QuestUpdate
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        json_bytes(&self.value)
    }
}
