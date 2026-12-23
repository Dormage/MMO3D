//! `COMBAT_UPDATE`: a complete frame, or the final chunk of a large frame.

use crate::game::models::combat::Frame;
use crate::protocol::codec;
use crate::protocol::packet::HEADER_SIZE;
use crate::protocol::{MessageType, ProtocolError};

use super::{EncodedMessage, NetEncodable, write_json};

impl NetEncodable for Frame {
    fn message_type(&self) -> MessageType {
        MessageType::CombatUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_json(out, self)
    }
}

/// Split one frame into the packets the client expects. Smartphone-sized
/// frames stay in one `COMBAT_UPDATE`; larger bodies use `COMBAT_FRAGMENT`
/// packets and end with a `COMBAT_UPDATE` that carries the final chunk.
pub fn encode_combat_frames(
    frame: &Frame,
    sequence: u16,
) -> Result<Vec<EncodedMessage>, ProtocolError> {
    let mut bytes = Vec::with_capacity(HEADER_SIZE + 256);
    bytes.resize(HEADER_SIZE, 0);
    write_json(&mut bytes, frame)?;
    let payload_len = bytes.len() - HEADER_SIZE;
    if payload_len == 0 {
        return Ok(Vec::new());
    }
    if payload_len <= 48_000 {
        let bytes = codec::finish(bytes, MessageType::CombatUpdate, sequence)?;
        return Ok(vec![EncodedMessage {
            message_type: MessageType::CombatUpdate,
            bytes,
        }]);
    }

    let payload = &bytes[HEADER_SIZE..];
    let mut messages = Vec::new();
    let mut offset = 0;
    while offset < payload.len() {
        let end = (offset + 48_000).min(payload.len());
        let message_type = if end == payload.len() {
            MessageType::CombatUpdate
        } else {
            MessageType::CombatFragment
        };
        let bytes = codec::encode_payload(message_type, sequence, &payload[offset..end])?;
        messages.push(EncodedMessage {
            message_type,
            bytes,
        });
        offset = end;
    }
    Ok(messages)
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::*;
    use crate::protocol::codec;

    fn frame(events: Vec<serde_json::Value>) -> Frame {
        let mut frame = Frame::empty();
        frame.events = std::sync::Arc::new(events);
        frame
    }

    #[test]
    fn small_frame_uses_one_packet_with_the_same_bytes() {
        let frame = frame(vec![json!(["hit", 1, 2, "sword", 3])]);
        let messages = encode_combat_frames(&frame, 7).unwrap();
        assert_eq!(messages.len(), 1);
        assert_eq!(messages[0].message_type, MessageType::CombatUpdate);
        assert_eq!(messages[0].bytes, frame.encode(7).unwrap());
    }

    #[test]
    fn large_frame_splits_without_changing_the_payload() {
        let frame = frame(vec![json!(["hit", 1, 2, "sword", "x".repeat(60_000)])]);
        let payload = frame.payload().unwrap();
        assert!(payload.len() > 48_000);
        assert!(payload.len() < 65_527 - HEADER_SIZE);

        let messages = encode_combat_frames(&frame, 7).unwrap();
        assert_eq!(messages.len(), 2);
        assert_eq!(messages[0].message_type, MessageType::CombatFragment);
        assert_eq!(messages[1].message_type, MessageType::CombatUpdate);
        let mut joined = Vec::new();
        for message in &messages {
            joined.extend_from_slice(&codec::decode(&message.bytes).unwrap().payload);
        }
        assert_eq!(joined, payload);
    }
}
