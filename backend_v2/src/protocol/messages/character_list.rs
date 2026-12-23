//! `CHARACTER_LIST`: the roster shown after a lobby login.

use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;

#[derive(Debug, Clone)]
pub struct GearPiece {
    pub slot: String,
    pub key: String,
    pub tier: u8,
}

#[derive(Debug, Clone)]
pub struct CharacterListHero {
    pub id: i32,
    pub name: String,
    pub region: u8,
    pub gear: Vec<GearPiece>,
    pub look: i32,
}

#[derive(Debug, Clone)]
pub struct CharacterList {
    pub message: String,
    pub heroes: Vec<CharacterListHero>,
}

impl NetEncodable for CharacterList {
    fn message_type(&self) -> MessageType {
        MessageType::CharacterList
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        let mut writer = Writer::new();
        writer.write_string(&self.message)?;
        writer.write_u8(self.heroes.len() as u8);
        for hero in &self.heroes {
            writer.write_i32(hero.id);
            writer.write_string(&hero.name)?;
            writer.write_u8(hero.region);
            writer.write_u8(hero.gear.len() as u8);
            for gear in &hero.gear {
                writer.write_string(&gear.slot)?;
                writer.write_string(&gear.key)?;
                writer.write_u8(gear.tier);
            }
        }
        if self.heroes.iter().any(|hero| hero.look != 0) {
            for hero in &self.heroes {
                writer.write_i32(hero.look);
            }
        }
        Ok(writer.into_bytes())
    }
}
