//! `NPC_LAYOUT`: the current editable NPC placement for one region.

use crate::game::models::npc::NpcLayout;
use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;

impl NetEncodable for NpcLayout {
    fn message_type(&self) -> MessageType {
        MessageType::NpcLayout
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        Ok(self.packet().as_bytes().to_vec())
    }
}
