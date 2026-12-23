//! Packet framing: 8-byte big-endian header plus payload.
//!
//! Header layout: length (u16), sequence (u16), message type (u16), checksum
//! (u16). The checksum is the XOR of every payload byte, mixed with the low
//! bytes of the message type and sequence.

use crate::protocol::error::ProtocolError;
use crate::protocol::message_type::MessageType;
use crate::protocol::packet::{HEADER_SIZE, MAX_LENGTH, Packet};

pub fn checksum(payload: &[u8], message_type: u16, sequence: u16) -> u16 {
    let mut checksum: u16 = 0;
    for byte in payload {
        checksum ^= u16::from(*byte);
    }
    checksum ^= message_type & 0xFF;
    checksum ^= sequence & 0xFF;
    // Java masks the wider int with 0xFFFF here. The value already fits in u16.
    checksum
}

pub fn encode_payload(
    message_type: MessageType,
    sequence: u16,
    payload: &[u8],
) -> Result<Vec<u8>, ProtocolError> {
    let length = HEADER_SIZE + payload.len();
    if length > MAX_LENGTH {
        return Err(ProtocolError::TooLong { actual: length });
    }
    let mut bytes = Vec::with_capacity(length);
    bytes.resize(HEADER_SIZE, 0);
    bytes.extend_from_slice(payload);
    finish(bytes, message_type, sequence)
}

/// Fill the header of a buffer whose payload starts at `HEADER_SIZE`.
pub fn finish(
    mut bytes: Vec<u8>,
    message_type: MessageType,
    sequence: u16,
) -> Result<Vec<u8>, ProtocolError> {
    let length = bytes.len();
    if length < HEADER_SIZE {
        return Err(ProtocolError::TooShort { actual: length });
    }
    if length > MAX_LENGTH {
        return Err(ProtocolError::TooLong { actual: length });
    }
    let checksum = checksum(&bytes[HEADER_SIZE..], message_type.value(), sequence);
    bytes[0..2].copy_from_slice(&(length as u16).to_be_bytes());
    bytes[2..4].copy_from_slice(&sequence.to_be_bytes());
    bytes[4..6].copy_from_slice(&message_type.value().to_be_bytes());
    bytes[6..8].copy_from_slice(&checksum.to_be_bytes());
    Ok(bytes)
}

#[cfg(test)]
pub fn encode(packet: &Packet) -> Result<Vec<u8>, ProtocolError> {
    encode_payload(packet.message_type, packet.sequence, &packet.payload)
}

pub fn decode(bytes: &[u8]) -> Result<Packet, ProtocolError> {
    let actual = bytes.len();
    if actual < HEADER_SIZE {
        return Err(ProtocolError::TooShort { actual });
    }
    if actual > MAX_LENGTH {
        return Err(ProtocolError::TooLong { actual });
    }
    let declared = u16::from_be_bytes([bytes[0], bytes[1]]);
    let sequence = u16::from_be_bytes([bytes[2], bytes[3]]);
    let type_value = u16::from_be_bytes([bytes[4], bytes[5]]);
    let declared_checksum = u16::from_be_bytes([bytes[6], bytes[7]]);
    if usize::from(declared) < HEADER_SIZE {
        return Err(ProtocolError::DeclaredLengthTooSmall { declared });
    }
    if usize::from(declared) > MAX_LENGTH {
        return Err(ProtocolError::DeclaredLengthTooLong { declared });
    }
    if usize::from(declared) != actual {
        return Err(ProtocolError::LengthMismatch { declared, actual });
    }
    let message_type = MessageType::from_value(type_value)
        .ok_or(ProtocolError::UnknownMessageType { value: type_value })?;
    let payload = &bytes[HEADER_SIZE..];
    let expected = checksum(payload, type_value, sequence);
    if expected != declared_checksum {
        return Err(ProtocolError::BadChecksum {
            expected,
            actual: declared_checksum,
        });
    }
    Ok(Packet {
        sequence,
        message_type,
        payload: payload.to_vec(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::binary::{Reader, Writer};

    fn frame(hex: &str) -> Vec<u8> {
        hex::decode(hex).unwrap()
    }

    // Golden frames captured from the Java PacketEncoder before the port.
    #[test]
    fn encodes_golden_frames() {
        assert_eq!(
            hex::encode(encode(&Packet::empty(0, MessageType::Ping)).unwrap()),
            "0008000000030003"
        );
        assert_eq!(
            hex::encode(
                encode(
                    &Packet::new(
                        0x1234,
                        MessageType::LoginRequest,
                        vec![1, 2, 3, 0x7F, 0x80, 0xFF]
                    )
                    .unwrap()
                )
                .unwrap()
            ),
            "000e1234000100350102037f80ff"
        );
        assert_eq!(
            hex::encode(
                encode(
                    &Packet::new(
                        0xFFFF,
                        MessageType::InventoryRequest,
                        vec![1, 2, 3, 0x7F, 0x80, 0xFF]
                    )
                    .unwrap()
                )
                .unwrap()
            ),
            "000effff020f00f00102037f80ff"
        );
        assert_eq!(
            hex::encode(
                encode(
                    &Packet::new(7, MessageType::Pong, vec![1, 2, 3, 0x7F, 0x80, 0xFF]).unwrap()
                )
                .unwrap()
            ),
            "000e0007000400030102037f80ff"
        );
        let mut writer = Writer::new();
        writer.write_string("héllo").unwrap();
        assert_eq!(hex::encode(writer.into_bytes()), "000668c3a96c6c6f");
    }

    #[test]
    fn decodes_golden_frames() {
        let packet = decode(&frame("000e1234000100350102037f80ff")).unwrap();
        assert_eq!(packet.sequence, 0x1234);
        assert_eq!(packet.message_type, MessageType::LoginRequest);
        assert_eq!(packet.payload, vec![1, 2, 3, 0x7F, 0x80, 0xFF]);
    }

    #[test]
    fn rejects_bad_frames() {
        assert_eq!(
            decode(&frame("0008000000030004")),
            Err(ProtocolError::BadChecksum {
                expected: 3,
                actual: 4
            })
        );
        assert_eq!(
            decode(&frame("0009000000030003")),
            Err(ProtocolError::LengthMismatch {
                declared: 9,
                actual: 8
            })
        );
        let mut unknown = frame("0008000000030003");
        unknown[4] = 0x12;
        unknown[5] = 0x34;
        unknown[6] = 0x03;
        unknown[7] = 0x03;
        assert_eq!(
            decode(&unknown),
            Err(ProtocolError::UnknownMessageType { value: 0x1234 })
        );
        assert_eq!(decode(&[0; 7]), Err(ProtocolError::TooShort { actual: 7 }));
    }

    #[test]
    fn round_trips_payload() {
        let bytes = frame("000668c3a96c6c6f");
        let mut reader = Reader::new(&bytes);
        assert_eq!(reader.read_string().unwrap(), "héllo");
    }
}
