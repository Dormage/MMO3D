//! `GROUND_UPDATE`: ids of nearby ground drops for one player.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, json_bytes};

#[derive(Debug, Clone)]
pub struct GroundUpdate(pub Vec<i64>);

impl NetEncodable for GroundUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::GroundUpdate
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        json_bytes(&self.0)
    }
}
