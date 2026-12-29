//! `TELEPORT_LAYOUT`: where the teleports of all maps stand and lead. Only
//! clients that announced their version know this message.

use crate::game::models::teleport::{Gate, Teleports};
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone)]
pub struct TeleportLayout<'a>(pub &'a Teleports);

impl NetEncodable for TeleportLayout<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::TeleportLayout
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        // A travel gate has no partner. Teleports without one stay hidden.
        let rows: Vec<(&Gate, &str)> = self
            .0
            .hubs()
            .map(|gate| (gate, ""))
            .chain(self.0.routes().map(|(gate, end)| (gate, end.id.as_str())))
            .collect();
        write_binary(out, |writer| {
            writer.write_u16_list_len(rows.len())?;
            for (gate, partner) in rows {
                writer.write_string(&gate.id)?;
                writer.write_string(&gate.region)?;
                writer.write_string(partner)?;
                for point in [gate.site(), gate.arrival()] {
                    writer.write_i32(point.x);
                    writer.write_i32(point.height);
                    writer.write_i32(point.y);
                }
            }
            Ok(())
        })
    }
}
