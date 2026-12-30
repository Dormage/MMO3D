//! `NPC_LAYOUT`: the current editable NPC placement for one region.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

/// The first client with the models of the scenery characters.
pub const SCENERY_SINCE_BUILD: i32 = 19;
/// The first client with the models of Tobin and Qadir.
pub const CONTACTS_SINCE_BUILD: i32 = 20;

/// The first client that can draw an NPC. Earlier ones never hear of it.
pub fn drawn_since(key: &str, scenery: bool) -> i32 {
    if matches!(key, "tobin" | "qadir") {
        CONTACTS_SINCE_BUILD
    } else if scenery {
        SCENERY_SINCE_BUILD
    } else {
        0
    }
}

#[derive(Debug, Clone)]
pub struct NpcActor {
    pub id: i32,
    pub key: String,
    pub pos: [i32; 3],
    pub yaw: i64,
    pub approach: [i32; 3],
}

#[derive(Debug, Clone)]
pub struct NpcLayoutMessage<'a> {
    pub region: &'a str,
    pub actors: &'a [NpcActor],
}

impl NetEncodable for NpcLayoutMessage<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::NpcLayout
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_string(self.region)?;
            writer.write_u16_list_len(self.actors.len())?;
            for actor in self.actors {
                writer.write_i32(actor.id);
                writer.write_string(&actor.key)?;
                for value in actor.pos {
                    writer.write_i32(value);
                }
                writer.write_i64(actor.yaw);
                for value in actor.approach {
                    writer.write_i32(value);
                }
            }
            Ok(())
        })
    }
}
