//! `QUEST_UPDATE`: quest definitions, available quests, and progress.

use indexmap::IndexMap;
use serde::Serialize;
use serde_json::{Map, Value};

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_json};

#[derive(Debug, Clone, Serialize)]
pub struct QuestUpdate {
    pub revision: i32,
    pub definitions: Map<String, Value>,
    pub available: Vec<String>,
    pub states: IndexMap<String, QuestState>,
    pub message: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct QuestState {
    pub state: String,
    pub ready: bool,
    #[serde(skip_serializing_if = "is_zero")]
    pub completed_at: i64,
    pub objectives: IndexMap<String, ObjectiveState>,
}

#[derive(Debug, Clone, Serialize)]
pub struct ObjectiveState {
    pub count: i32,
    pub progress: i32,
    pub complete: bool,
}

fn is_zero(value: &i64) -> bool {
    *value == 0
}

impl NetEncodable for QuestUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::QuestUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_json(out, self)
    }
}
