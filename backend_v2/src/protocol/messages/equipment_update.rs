//! `EQUIPMENT_UPDATE`: one hero's worn gear and appearance.

use std::collections::BTreeMap;

use serde::Serialize;

use crate::game::models::inventory::BagItem;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_json};

#[derive(Debug, Serialize)]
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
        write_json(out, self)
    }
}
