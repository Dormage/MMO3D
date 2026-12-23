//! `GROUND_UPDATE`: ids of nearby ground drops for one player.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone)]
pub struct GroundUpdate(pub Vec<i64>);

impl NetEncodable for GroundUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::GroundUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_u16_list_len(self.0.len())?;
            for id in &self.0 {
                writer.write_i64(*id);
            }
            Ok(())
        })
    }
}
