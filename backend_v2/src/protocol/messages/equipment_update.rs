//! `EQUIPMENT_UPDATE`: one hero's worn gear and appearance.

use std::collections::BTreeMap;

use crate::game::models::inventory::BagItem;
use crate::protocol::{MessageType, ProtocolError};

use super::fields::write_item;
use super::{NetEncodable, write_binary};

#[derive(Debug)]
pub struct EquipmentUpdate<'a> {
    pub id: i64,
    pub username: &'a str,
    pub slots: &'a BTreeMap<String, BagItem>,
    pub look: i32,
}

impl NetEncodable for EquipmentUpdate<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::EquipmentUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_i32(self.id as i32);
            writer.write_string(self.username)?;
            writer.write_u16_list_len(self.slots.len())?;
            for (slot, item) in self.slots {
                writer.write_string(slot)?;
                write_item(writer, item)?;
            }
            writer.write_i32(self.look);
            Ok(())
        })
    }
}
