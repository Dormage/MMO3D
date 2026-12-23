//! `COMBAT_UPDATE`: a complete frame, or the final chunk of a large frame.

use std::collections::BTreeMap;

use crate::game::models::combat::{CastView, CombatEvent, EffectView, Frame, Status, Windup};
use crate::game::services::gathering::GatheringState;
use crate::protocol::binary::Writer;
use crate::protocol::codec;
use crate::protocol::packet::HEADER_SIZE;
use crate::protocol::{MessageType, ProtocolError};

use super::{EncodedMessage, NetEncodable, write_binary};

impl NetEncodable for Frame {
    fn message_type(&self) -> MessageType {
        MessageType::CombatUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_i64(self.tick);
            writer.write_u16_list_len(self.resources.len())?;
            for resource in self.resources.iter() {
                write_resource(writer, resource)?;
            }
            write_statuses(writer, &self.heroes)?;
            write_statuses(writer, &self.monsters)?;
            writer.write_u16_list_len(self.events.len())?;
            for event in self.events.iter() {
                write_event(writer, event)?;
            }
            writer.write_u16_list_len(self.cooldowns.len())?;
            for (key, until) in &self.cooldowns {
                writer.write_string(key)?;
                writer.write_i64(*until);
            }
            writer.write_i64(self.gcd);
            writer.write_string(&self.message)?;
            writer.write_i32(self.opponent as i32);
            writer.write_u8(u8::from(self.invited));
            writer.write_u8(u8::from(self.duel));
            writer.write_i64(self.duel_ready);
            writer.write_string(&self.opponent_name)?;
            writer.write_u8(u8::from(self.pvp));
            writer.write_i32(self.inspected as i32);
            writer.write_u8(self.engagement);
            writer.write_u16_list_len(self.foes.len())?;
            for foe in &self.foes {
                writer.write_i32(*foe as i32);
            }
            Ok(())
        })
    }
}

fn write_resource(writer: &mut Writer, resource: &GatheringState) -> Result<(), ProtocolError> {
    writer.write_i64(resource.id);
    writer.write_string(&resource.kind)?;
    writer.write_i32(resource.site);
    writer.write_i32(resource.hp);
    writer.write_i64(resource.worker);
    writer.write_i64(resource.start);
    writer.write_i64(resource.contact);
    for value in resource.coords {
        writer.write_i32(value);
    }
    Ok(())
}

fn write_statuses(
    writer: &mut Writer,
    statuses: &BTreeMap<i64, Status>,
) -> Result<(), ProtocolError> {
    writer.write_u16_list_len(statuses.len())?;
    for (id, status) in statuses {
        writer.write_i32(*id as i32);
        write_status(writer, status)?;
    }
    Ok(())
}

fn write_status(writer: &mut Writer, status: &Status) -> Result<(), ProtocolError> {
    writer.write_i32(status.hp);
    writer.write_i32(status.max);
    writer.write_i64(status.target);
    let mut flags = 0u8;
    if status.name.is_some() {
        flags |= 1;
    }
    if status.cast.is_some() {
        flags |= 2;
    }
    if status.windup.is_some() {
        flags |= 4;
    }
    if status.hostile.is_some() {
        flags |= 8;
    }
    writer.write_u8(flags);
    if let Some(name) = &status.name {
        writer.write_string(name)?;
    }
    writer.write_u16_list_len(status.effects.len())?;
    for (key, effect) in &status.effects {
        writer.write_string(key)?;
        write_effect(writer, effect);
    }
    if let Some(cast) = &status.cast {
        write_cast(writer, cast)?;
    }
    if let Some(windup) = &status.windup {
        write_windup(writer, windup)?;
    }
    if let Some(hostile) = status.hostile {
        writer.write_u8(u8::from(hostile));
    }
    Ok(())
}

fn write_effect(writer: &mut Writer, effect: &EffectView) {
    writer.write_i32(effect.count);
    writer.write_i32(effect.tier);
    writer.write_i64(effect.source);
    writer.write_i32(effect.absorbed);
    writer.write_i64(effect.end);
    writer.write_i64(effect.next);
}

fn write_cast(writer: &mut Writer, cast: &CastView) -> Result<(), ProtocolError> {
    writer.write_i32(cast.slot as i32);
    writer.write_string(&cast.key)?;
    writer.write_i64(cast.victim);
    writer.write_i64(cast.start);
    writer.write_i64(cast.end);
    Ok(())
}

fn write_windup(writer: &mut Writer, windup: &Windup) -> Result<(), ProtocolError> {
    writer.write_string(&windup.key)?;
    writer.write_i64(windup.victim);
    writer.write_i64(windup.start);
    writer.write_i64(windup.end);
    writer.write_f64(windup.reach);
    match windup.yaw {
        Some(yaw) => {
            writer.write_u8(1);
            writer.write_f64(yaw);
        }
        None => writer.write_u8(0),
    }
    Ok(())
}

fn write_event(writer: &mut Writer, event: &CombatEvent) -> Result<(), ProtocolError> {
    writer.write_string(&event.kind)?;
    writer.write_i32(event.from as i32);
    writer.write_i32(event.to as i32);
    writer.write_string(&event.key)?;
    writer.write_i64(event.amount);
    Ok(())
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
    frame.write_payload(&mut bytes)?;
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
    use super::*;
    use crate::protocol::codec;

    fn frame(events: Vec<CombatEvent>) -> Frame {
        let mut frame = Frame::empty();
        frame.events = std::sync::Arc::new(events);
        frame
    }

    fn event(key: &str) -> CombatEvent {
        CombatEvent {
            kind: "hit".to_string(),
            from: 1,
            to: 2,
            key: key.to_string(),
            amount: 3,
        }
    }

    #[test]
    fn small_frame_uses_one_packet_with_the_same_bytes() {
        let frame = frame(vec![event("sword")]);
        let messages = encode_combat_frames(&frame, 7).unwrap();
        assert_eq!(messages.len(), 1);
        assert_eq!(messages[0].message_type, MessageType::CombatUpdate);
        assert_eq!(messages[0].bytes, frame.encode(7).unwrap());
    }

    #[test]
    fn large_frame_splits_without_changing_the_payload() {
        let frame = frame((0..60).map(|_| event(&"x".repeat(1000))).collect());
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
