//! `CHARACTER_LIST`: the roster shown after a lobby login.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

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
    pub gold: i64,
}

/// The first client that reads the gold of each character.
pub const GOLD_SINCE_BUILD: i32 = 19;

#[derive(Debug, Clone)]
pub struct CharacterList {
    pub message: String,
    pub heroes: Vec<CharacterListHero>,
    pub include_gold: bool,
}

impl NetEncodable for CharacterList {
    fn message_type(&self) -> MessageType {
        MessageType::CharacterList
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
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
            // Older clients accept only an optional block of appearance values.
            // With balances, always include that block, even for default looks.
            if self.include_gold || self.heroes.iter().any(|hero| hero.look != 0) {
                for hero in &self.heroes {
                    writer.write_i32(hero.look);
                }
            }
            if self.include_gold {
                for hero in &self.heroes {
                    writer.write_i64(hero.gold);
                }
            }
            Ok(())
        })
    }
}
