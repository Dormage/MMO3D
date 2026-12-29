//! `SAFE_ZONES`: the safe ground of one map, so the client can draw its edge.
//! Clients before build 13 drop the connection when they receive it.

use crate::game::models::safe_zone::SafeLayout;
use crate::game::models::teleport::SAFE_RADIUS;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

/// The first client that knows this message.
pub const SINCE_BUILD: i32 = 13;

#[derive(Debug, Clone)]
pub struct SafeZones<'a> {
    pub region: &'a str,
    pub layout: &'a SafeLayout,
}

impl NetEncodable for SafeZones<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::SafeZones
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        let millimetres = |metres: f64| (metres * 1000.0).round() as i32;
        write_binary(out, |writer| {
            writer.write_string(self.region)?;
            writer.write_i32(millimetres(SAFE_RADIUS));
            writer.write_u16_list_len(self.layout.rings().len())?;
            for [x, z] in self.layout.rings() {
                writer.write_i32(millimetres(*x));
                writer.write_i32(millimetres(*z));
            }
            writer.write_u16_list_len(self.layout.zones().len())?;
            for zone in self.layout.zones() {
                writer.write_u16_list_len(zone.vertices.len())?;
                for [x, z] in &zone.vertices {
                    writer.write_i32(millimetres(*x));
                    writer.write_i32(millimetres(*z));
                }
            }
            Ok(())
        })
    }
}
