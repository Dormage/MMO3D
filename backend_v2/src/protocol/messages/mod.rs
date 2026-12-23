//! Outbound message structs and their wire encoding.
//!
//! Each message owns its translation to payload bytes. The trait turns the
//! payload into a framed packet and returns the bytes the socket sends.

use serde::Serialize;

use super::codec;
use super::error::ProtocolError;
use super::message_type::MessageType;
use super::packet::HEADER_SIZE;

pub mod arena_update;
pub mod auction_history;
pub mod auction_listings;
pub mod character_list;
pub mod chat_message;
pub mod combat_fragment;
pub mod combat_update;
pub mod enter_world_snapshot;
pub mod entity_move_plan;
pub mod equipment_update;
pub mod ground_update;
pub mod inventory_update;
pub mod login_response;
pub mod monster_snapshot;
pub mod npc_layout;
pub mod quest_update;
pub mod session_ticket;
pub mod social_update;
pub mod zone_update;

/// One framed packet ready for the socket, with its message type kept for
/// logging and tests.
#[derive(Debug, Clone)]
pub struct EncodedMessage {
    pub message_type: MessageType,
    pub bytes: Vec<u8>,
}

/// A message payload produced once and framed for any connection sequence.
#[derive(Debug, Clone)]
pub struct EncodedPayload {
    pub message_type: MessageType,
    pub payload: Vec<u8>,
}

impl EncodedPayload {
    pub fn encode(&self, sequence: u16) -> Result<EncodedMessage, ProtocolError> {
        let bytes = codec::encode_payload(self.message_type, sequence, &self.payload)?;
        Ok(EncodedMessage {
            message_type: self.message_type,
            bytes,
        })
    }
}

/// A value that knows how to become one wire packet.
pub trait NetEncodable {
    fn message_type(&self) -> MessageType;

    /// Append the payload to `out`. Message implementations write JSON or
    /// binary fields directly here.
    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError>;

    /// Produce the payload bytes for broadcasts and tests.
    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        let mut out = Vec::new();
        self.write_payload(&mut out)?;
        Ok(out)
    }

    /// Serialize the payload once so several connections can share it.
    fn encoded_payload(&self) -> Result<EncodedPayload, ProtocolError> {
        Ok(EncodedPayload {
            message_type: self.message_type(),
            payload: self.payload()?,
        })
    }

    /// Build the packet directly: reserve the header, write the payload,
    /// then fill the header and checksum.
    fn encode(&self, sequence: u16) -> Result<Vec<u8>, ProtocolError> {
        let mut bytes = Vec::with_capacity(HEADER_SIZE + 128);
        bytes.resize(HEADER_SIZE, 0);
        self.write_payload(&mut bytes)?;
        codec::finish(bytes, self.message_type(), sequence)
    }
}

/// Write JSON into a caller-owned buffer without building a JSON tree.
fn write_json<T: Serialize>(out: &mut Vec<u8>, value: &T) -> Result<(), ProtocolError> {
    serde_json::to_writer(out, value).map_err(|error| ProtocolError::Serialization {
        message: error.to_string(),
    })
}

/// Let a binary message write through a temporary `Writer` that owns `out`.
/// The buffer is restored even when a string fails validation.
fn write_binary(
    out: &mut Vec<u8>,
    write: impl FnOnce(&mut super::binary::Writer) -> Result<(), ProtocolError>,
) -> Result<(), ProtocolError> {
    let mut writer = super::binary::Writer::with_buffer(std::mem::take(out));
    let result = write(&mut writer);
    *out = writer.into_bytes();
    result
}
