//! `ZONE_UPDATE`: scene entry coordinates, or a travel failure message.

use crate::game::models::nav::Point;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone)]
pub enum ZoneUpdate {
    Ready {
        region: u8,
        position: Point,
        gate: Point,
        approach: Point,
    },
    Error {
        message: String,
    },
}

impl NetEncodable for ZoneUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::ZoneUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            match self {
                Self::Ready {
                    region,
                    position,
                    gate,
                    approach,
                } => {
                    writer.write_u8(*region);
                    for point in [position, gate, approach] {
                        writer.write_i32(point.x);
                        writer.write_i32(point.height);
                        writer.write_i32(point.y);
                    }
                }
                Self::Error { message } => {
                    writer.write_u8(0);
                    writer.write_string(message)?;
                }
            }
            Ok(())
        })
    }
}
