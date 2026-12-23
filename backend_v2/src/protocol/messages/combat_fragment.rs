//! `COMBAT_FRAGMENT`: one non-final chunk of a large combat frame.

use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;

#[derive(Debug, Clone)]
pub struct CombatFragment {
    pub payload: Vec<u8>,
}

impl NetEncodable for CombatFragment {
    fn message_type(&self) -> MessageType {
        MessageType::CombatFragment
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        Ok(self.payload.clone())
    }
}
