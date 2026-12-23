//! Outbound message structs and their wire encoding.
//!
//! Each message owns its translation to payload bytes. The trait turns the
//! payload into a framed packet and returns the bytes the socket sends.

use serde::Serialize;

use super::codec;
use super::error::ProtocolError;
use super::message_type::MessageType;
use super::packet::Packet;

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
        let bytes = encode_packet(self.message_type, sequence, self.payload.clone())?;
        Ok(EncodedMessage {
            message_type: self.message_type,
            bytes,
        })
    }
}

/// A value that knows how to become a wire packet.
pub trait NetEncodable {
    fn message_type(&self) -> MessageType;

    fn payload(&self) -> Result<Vec<u8>, ProtocolError>;

    /// Serialize the payload once so several connections can share it.
    fn encoded_payload(&self) -> Result<EncodedPayload, ProtocolError> {
        Ok(EncodedPayload {
            message_type: self.message_type(),
            payload: self.payload()?,
        })
    }

    /// Create the packet and encode its header, checksum, and payload.
    fn encode(&self, sequence: u16) -> Result<Vec<u8>, ProtocolError> {
        encode_packet(self.message_type(), sequence, self.payload()?)
    }
}

fn encode_packet(
    message_type: MessageType,
    sequence: u16,
    payload: Vec<u8>,
) -> Result<Vec<u8>, ProtocolError> {
    let packet = Packet::new(sequence, message_type, payload)?;
    codec::encode(&packet)
}

fn json_bytes<T: Serialize>(value: &T) -> Result<Vec<u8>, ProtocolError> {
    serde_json::to_vec(value).map_err(|error| ProtocolError::Serialization {
        message: error.to_string(),
    })
}

fn json_value<T: Serialize>(value: &T) -> Result<serde_json::Value, ProtocolError> {
    serde_json::to_value(value).map_err(|error| ProtocolError::Serialization {
        message: error.to_string(),
    })
}
