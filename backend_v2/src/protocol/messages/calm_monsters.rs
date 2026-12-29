//! `CALM_MONSTERS`: the monsters of one map that never attack first, so the
//! client can show them in yellow. Clients before build 14 drop the connection
//! when they receive it.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

/// The first client that knows this message.
pub const SINCE_BUILD: i32 = 14;

#[derive(Debug, Clone)]
pub struct CalmMonsters<'a> {
    pub region: &'a str,
    pub species: Vec<&'a str>,
}

impl NetEncodable for CalmMonsters<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::CalmMonsters
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_string(self.region)?;
            writer.write_u16_list_len(self.species.len())?;
            for species in &self.species {
                writer.write_string(species)?;
            }
            Ok(())
        })
    }
}
