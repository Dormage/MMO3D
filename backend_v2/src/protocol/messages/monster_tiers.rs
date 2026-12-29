//! `MONSTER_TIERS`: gear tier and rank of every monster in the live roster.
//!
//! Only sent to clients that asked with `MONSTER_TIERS_REQUEST`. Older clients
//! drop the connection when they receive a message they do not know.

use crate::content::roster::{Rank, Roster};
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug)]
pub struct MonsterTiers<'a>(pub &'a Roster);

impl NetEncodable for MonsterTiers<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::MonsterTiers
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_u16_list_len(self.0.monsters().len())?;
            for (species, row) in self.0.monsters() {
                writer.write_string(species)?;
                writer.write_u8(row.tier as u8);
                writer.write_u8(u8::from(row.rank == Rank::Boss));
            }
            Ok(())
        })
    }
}
