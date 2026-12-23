//! `SESSION_TICKET`: the opaque resume token for the current connection.

use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;

#[derive(Debug, Clone)]
pub struct SessionTicket(pub Vec<u8>);

impl NetEncodable for SessionTicket {
    fn message_type(&self) -> MessageType {
        MessageType::SessionTicket
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        Ok(self.0.clone())
    }
}
