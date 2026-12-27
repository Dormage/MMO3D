//! `COMBAT_UPDATE`: a complete frame, or the final chunk of a large frame.

use std::collections::BTreeMap;
use std::hash::{DefaultHasher, Hash, Hasher};

use crate::game::models::combat::{CastView, CombatEvent, EffectView, Frame, Status, Windup};
use crate::game::services::gathering::GatheringState;
use crate::protocol::binary::Writer;
use crate::protocol::codec;
use crate::protocol::packet::HEADER_SIZE;
use crate::protocol::{MessageType, ProtocolError};

use super::{EncodedMessage, NetEncodable, write_binary};

/// Resource count reserved for "keep the resource list from the last frame".
pub const RESOURCES_UNCHANGED: u16 = u16::MAX;

impl NetEncodable for Frame {
    fn message_type(&self) -> MessageType {
        MessageType::CombatUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_frame_payload(self, out, true, true)
    }
}

/// A signature leaves out what does not count as a change: resources, one-shot
/// events, and messages (`include_transient` is false). Its bytes are only
/// hashed, never sent.
fn write_frame_payload(
    frame: &Frame,
    out: &mut Vec<u8>,
    include_resources: bool,
    include_transient: bool,
) -> Result<(), ProtocolError> {
    write_binary(out, |writer| {
        writer.write_i64(frame.tick);
        if include_resources {
            writer.write_u16_list_len(frame.resources.len())?;
            for resource in frame.resources.iter() {
                write_resource(writer, resource)?;
            }
        } else {
            writer.write_u16(RESOURCES_UNCHANGED);
        }
        match &frame.shared {
            Some(shared) if include_transient => {
                shared.write(writer, &frame.heroes, &frame.monsters)?;
            }
            shared => {
                if let Some(shared) = shared {
                    shared.write_signature(writer);
                }
                write_statuses(writer, &frame.heroes)?;
                write_statuses(writer, &frame.monsters)?;
            }
        }
        if include_transient {
            writer.write_u16_list_len(frame.events.len())?;
            for event in frame.events.iter() {
                write_event(writer, event)?;
            }
        } else {
            writer.write_u16_list_len(0)?;
        }
        writer.write_u16_list_len(frame.cooldowns.len())?;
        for (key, until) in &frame.cooldowns {
            writer.write_string(key)?;
            writer.write_i64(*until);
        }
        writer.write_i64(frame.gcd);
        if include_transient {
            writer.write_string(&frame.message)?;
        } else {
            writer.write_string("")?;
        }
        writer.write_i32(frame.opponent as i32);
        writer.write_u8(u8::from(frame.invited));
        writer.write_u8(u8::from(frame.duel));
        writer.write_i64(frame.duel_ready);
        writer.write_string(&frame.opponent_name)?;
        writer.write_u8(u8::from(frame.pvp));
        writer.write_i32(frame.inspected as i32);
        writer.write_u8(frame.engagement);
        writer.write_u16_list_len(frame.foes.len())?;
        for foe in &frame.foes {
            writer.write_i32(*foe as i32);
        }
        // Present only during a duel, as the last bytes of the frame.
        if let Some(area) = &frame.duel_area {
            for value in area.center {
                writer.write_i32(value);
            }
            writer.write_i32(area.radius);
            writer.write_i64(area.leave);
            writer.write_i64(area.rival_leave);
        }
        Ok(())
    })
}

/// Hash the durable state in a frame. The tick, resources, per-frame events,
/// and one-shot message are left out so those fields don't force a resend.
pub fn combat_signature(frame: &Frame) -> Result<u64, ProtocolError> {
    let mut bytes = Vec::with_capacity(256);
    write_frame_payload(frame, &mut bytes, false, false)?;
    let mut hasher = DefaultHasher::new();
    bytes[8..].hash(&mut hasher);
    Ok(hasher.finish())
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

pub(super) fn write_status(writer: &mut Writer, status: &Status) -> Result<(), ProtocolError> {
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
    encode_combat_frames_with(frame, sequence, true)
}

/// Encode a frame, optionally replacing the resource rows with the
/// unchanged-resources sentinel.
pub fn encode_combat_frames_with(
    frame: &Frame,
    sequence: u16,
    include_resources: bool,
) -> Result<Vec<EncodedMessage>, ProtocolError> {
    let shared = frame.shared.as_ref().map_or(0, |shared| shared.len());
    let mut bytes = Vec::with_capacity(HEADER_SIZE + 256 + shared);
    bytes.resize(HEADER_SIZE, 0);
    write_frame_payload(frame, &mut bytes, include_resources, true)?;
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

    fn resource() -> GatheringState {
        GatheringState {
            id: 1,
            kind: "wood".to_string(),
            site: 0,
            hp: 10,
            worker: 0,
            start: 0,
            contact: 0,
            coords: [1, 2, 3],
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

    #[test]
    fn omitted_resources_use_the_reserved_count() {
        let mut frame = Frame::empty();
        frame.resources = std::sync::Arc::new(vec![resource()]);
        let full = encode_combat_frames_with(&frame, 7, true).unwrap();
        let omitted = encode_combat_frames_with(&frame, 7, false).unwrap();
        assert_eq!(full.len(), 1);
        assert_eq!(omitted.len(), 1);
        let full_payload = &full[0].bytes[HEADER_SIZE..];
        let omitted_payload = &omitted[0].bytes[HEADER_SIZE..];
        assert_eq!(&full_payload[8..10], &1u16.to_be_bytes());
        assert_eq!(&omitted_payload[8..10], &RESOURCES_UNCHANGED.to_be_bytes());
        assert_eq!(omitted_payload.len() + 58, full_payload.len());
    }

    #[test]
    fn combat_signature_ignores_tick_resources_and_one_shot_fields() {
        let mut left = Frame::empty();
        left.tick = 10;
        left.resources = std::sync::Arc::new(vec![resource()]);
        left.events = std::sync::Arc::new(vec![event("sword")]);
        left.message = "hello".to_string();
        let mut right = Frame::empty();
        right.tick = 999;
        assert_eq!(
            combat_signature(&left).unwrap(),
            combat_signature(&right).unwrap()
        );
        right.gcd = 5;
        assert_ne!(
            combat_signature(&left).unwrap(),
            combat_signature(&right).unwrap()
        );
    }
}
