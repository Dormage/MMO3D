//! `CHEST_UPDATE`: the contents of an opened chest, or its closing.

use crate::game::models::chest::Chest;
use crate::protocol::{MessageType, ProtocolError};

use super::fields::write_item;
use super::{NetEncodable, write_binary};

#[derive(Debug)]
pub enum ChestUpdate<'a> {
    Contents { id: i64, chest: &'a Chest },
    Closed { id: i64, message: &'a str },
}

impl NetEncodable for ChestUpdate<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::ChestUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            match self {
                Self::Closed { id, message } => {
                    writer.write_u8(0);
                    writer.write_i32(*id as i32);
                    writer.write_string(message)?;
                }
                Self::Contents { id, chest } => {
                    writer.write_u8(1);
                    writer.write_i32(*id as i32);
                    writer.write_u8(chest.tier as u8);
                    writer.write_i32(chest.gold);
                    writer.write_u16_list_len(chest.items.len())?;
                    for item in &chest.items {
                        write_item(writer, item)?;
                    }
                }
            }
            Ok(())
        })
    }
}
