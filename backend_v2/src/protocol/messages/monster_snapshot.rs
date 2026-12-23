//! `MONSTER_SNAPSHOT`: live monster targets and positions for one region.

use crate::game::models::nav::Point;
use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;

#[derive(Debug, Clone)]
pub struct MonsterEntry {
    pub id: i64,
    pub target: i64,
    pub point: Point,
    pub species: String,
}

#[derive(Debug, Clone)]
pub struct MonsterSnapshot {
    pub tick: u64,
    pub entries: Vec<MonsterEntry>,
}

impl NetEncodable for MonsterSnapshot {
    fn message_type(&self) -> MessageType {
        MessageType::MonsterSnapshot
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        let mut picked = Vec::new();
        let mut size = 10_usize;
        for entry in &self.entries {
            let entry_size = 22 + entry.species.len();
            if size + entry_size > 65_527 {
                break;
            }
            size += entry_size;
            picked.push(entry);
        }
        let mut writer = Writer::with_capacity(size);
        writer.write_u64(self.tick);
        writer.write_u16(picked.len() as u16);
        for entry in picked {
            writer.write_i32(entry.id as i32);
            writer.write_i32(entry.target as i32);
            writer.write_i32(entry.point.x);
            writer.write_i32(entry.point.height);
            writer.write_i32(entry.point.y);
            let _ = writer.write_string(&entry.species);
        }
        Ok(writer.into_bytes())
    }
}
