//! A decoded packet. The header length and checksum are derived from the
//! sequence, type, and payload, so they are not stored twice.

use crate::protocol::error::ProtocolError;
use crate::protocol::message_type::MessageType;

pub const HEADER_SIZE: usize = 8;
pub const MIN_LENGTH: usize = HEADER_SIZE;
pub const MAX_LENGTH: usize = 65_535;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Packet {
    pub sequence: u16,
    pub message_type: MessageType,
    pub payload: Vec<u8>,
}

impl Packet {
    pub fn new(
        sequence: u16,
        message_type: MessageType,
        payload: Vec<u8>,
    ) -> Result<Self, ProtocolError> {
        let length = HEADER_SIZE + payload.len();
        if length > MAX_LENGTH {
            return Err(ProtocolError::TooLong { actual: length });
        }
        Ok(Self {
            sequence,
            message_type,
            payload,
        })
    }

    pub fn empty(sequence: u16, message_type: MessageType) -> Self {
        Self {
            sequence,
            message_type,
            payload: Vec::new(),
        }
    }

    pub fn length(&self) -> usize {
        HEADER_SIZE + self.payload.len()
    }
}
