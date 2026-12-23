//! `COMBAT_UPDATE`: a complete frame, or the final chunk of a large frame.

use crate::game::models::combat::Frame;
use crate::protocol::{MessageType, ProtocolError};

use super::{EncodedMessage, NetEncodable, encode_packet};

impl NetEncodable for Frame {
    fn message_type(&self) -> MessageType {
        MessageType::CombatUpdate
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        super::json_bytes(self)
    }
}

/// Split one frame into the packets the client expects. Smartphone-sized
/// frames stay in one `COMBAT_UPDATE`; larger bodies use `COMBAT_FRAGMENT`
/// packets and end with a `COMBAT_UPDATE` that carries the final chunk.
pub fn encode_combat_frames(
    frame: &Frame,
    sequence: u16,
) -> Result<Vec<EncodedMessage>, ProtocolError> {
    let payload = frame.payload()?;
    if payload.is_empty() {
        return Ok(Vec::new());
    }
    if payload.len() <= 48_000 {
        return Ok(vec![EncodedMessage {
            message_type: MessageType::CombatUpdate,
            bytes: encode_packet(MessageType::CombatUpdate, sequence, payload)?,
        }]);
    }

    let mut messages = Vec::new();
    let mut offset = 0;
    while offset < payload.len() {
        let end = (offset + 48_000).min(payload.len());
        let message_type = if end == payload.len() {
            MessageType::CombatUpdate
        } else {
            MessageType::CombatFragment
        };
        let bytes = if message_type == MessageType::CombatFragment {
            super::combat_fragment::CombatFragment {
                payload: payload[offset..end].to_vec(),
            }
            .encode(sequence)?
        } else {
            encode_packet(
                MessageType::CombatUpdate,
                sequence,
                payload[offset..end].to_vec(),
            )?
        };
        messages.push(EncodedMessage {
            message_type,
            bytes,
        });
        offset = end;
    }
    Ok(messages)
}
