//! `ENTITY_MOVE_PLAN`: the accepted flag and sampled route after a click.

use crate::game::models::nav::Point;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone, Copy)]
pub struct EntityMovePlan<'a> {
    pub accepted: bool,
    pub route: &'a [Point],
}

impl NetEncodable for EntityMovePlan<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::EntityMovePlan
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        let stride = 1 + self.route.len() / 5400;
        let count = self.route.len().div_ceil(stride);
        out.reserve(1 + count * 12);
        write_binary(out, |writer| {
            writer.write_u8(u8::from(self.accepted));
            for index in (0..self.route.len()).step_by(stride) {
                let point = &self.route[(index + stride).min(self.route.len()) - 1];
                writer.write_i32(point.x);
                writer.write_i32(point.height);
                writer.write_i32(point.y);
            }
            Ok(())
        })
    }
}
