//! Fixed binary bodies for client requests.
//!
//! Handlers still own the player-visible validation and rejection messages.
//! This module only turns packet bytes into typed fields.

use crate::game::models::inventory::Command;
use crate::protocol::binary::Reader;

pub struct SocialRequest {
    pub count: Option<i32>,
    pub action: Option<String>,
    pub id: i32,
    pub slot: Option<String>,
    pub uid: i64,
    pub gold: i64,
    pub version: i64,
}

pub struct QuestRequest {
    pub quest: String,
    pub npc: i32,
    pub rev: i32,
}

pub struct HistoryQuery {
    pub key: String,
    pub tier: i32,
    pub days: i32,
}

pub fn open_npc(payload: &[u8]) -> Option<i32> {
    let mut reader = Reader::new(payload);
    let npc = reader.read_i32().ok()?;
    reader.is_empty().then_some(npc)
}

pub const MAX_CHAT_BYTES: usize = 1200;

pub fn chat(payload: &[u8]) -> Option<String> {
    let mut reader = Reader::new(payload);
    let text = reader.read_string_with_limit(MAX_CHAT_BYTES).ok()?;
    reader.is_empty().then_some(text)
}

pub fn quest(payload: &[u8]) -> Option<QuestRequest> {
    let mut reader = Reader::new(payload);
    let quest = reader.read_string().ok()?;
    let npc = reader.read_i32().ok()?;
    let rev = reader.read_i32().ok()?;
    reader
        .is_empty()
        .then_some(QuestRequest { quest, npc, rev })
}

pub fn auction_history(payload: &[u8]) -> Option<HistoryQuery> {
    let mut reader = Reader::new(payload);
    let key = reader.read_string().ok()?;
    let tier = reader.read_i32().ok()?;
    let days = reader.read_i32().ok()?;
    reader
        .is_empty()
        .then_some(HistoryQuery { key, tier, days })
}

/// The action tag is the index of the name in the client's action list.
/// An empty body is the legacy "no action" request.
pub fn social(payload: &[u8]) -> Result<Option<SocialRequest>, ()> {
    if payload.is_empty() {
        return Ok(None);
    }
    let mut reader = Reader::new(payload);
    let tag = reader.read_u8().map_err(|_| ())?;
    let action = match tag {
        0 => "inspect",
        1 => "invite",
        2 => "accept",
        3 => "decline",
        4 => "leave",
        5 => "trade",
        6 => "offer",
        7 => "confirm",
        8 => "cancel",
        9 => "exchange",
        _ => return Err(()),
    };
    let id = reader.read_i32().map_err(|_| ())?;
    let has_slot = reader.read_u8().map_err(|_| ())?;
    let slot = match has_slot {
        0 => None,
        1 => Some(reader.read_string().map_err(|_| ())?),
        _ => return Err(()),
    };
    let uid = reader.read_i64().map_err(|_| ())?;
    let gold = reader.read_i64().map_err(|_| ())?;
    let version = reader.read_i64().map_err(|_| ())?;
    let count = if action == "offer" && slot.is_some() && !reader.is_empty() {
        Some(reader.read_i32().map_err(|_| ())?)
    } else {
        None
    };
    if !reader.is_empty() {
        return Err(());
    }
    Ok(Some(SocialRequest {
        count,
        action: Some(action.to_string()),
        id,
        slot,
        uid,
        gold,
        version,
    }))
}

/// One guild request. The fields mean something different for each action.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct GuildRequest {
    pub action: &'static str,
    /// A character, guild or item number.
    pub id: i64,
    pub amount: i64,
    pub a: String,
    pub b: String,
}

/// The position is the tag. New actions go to the end.
const GUILD_ACTIONS: [&str; 29] = [
    "home",
    "create",
    "invite",
    "cancel_invite",
    "accept",
    "decline",
    "apply",
    "withdraw_application",
    "admit",
    "reject",
    "kick",
    "leave",
    "promote",
    "demote",
    "transfer",
    "permissions",
    "motd",
    "rename",
    "disband",
    "directory",
    "bank",
    "bank_close",
    "deposit_item",
    "withdraw_item",
    "deposit_gold",
    "withdraw_gold",
    "lock",
    "log",
    "collect",
];

pub fn guild(payload: &[u8]) -> Option<GuildRequest> {
    if payload.len() > 2048 {
        return None;
    }
    let mut reader = Reader::new(payload);
    let tag = reader.read_u8().ok()?;
    let request = GuildRequest {
        action: GUILD_ACTIONS.get(usize::from(tag)).copied()?,
        id: reader.read_i64().ok()?,
        amount: reader.read_i64().ok()?,
        a: reader.read_string().ok()?,
        b: reader.read_string().ok()?,
    };
    reader.is_empty().then_some(request)
}

/// Control characters and invisible marks that could disguise a line.
pub fn forbidden_character(character: char) -> bool {
    character.is_control()
        || matches!(character, '\u{2028}' | '\u{2029}' | '\u{fffd}')
        || matches!(
            character,
            '\u{00ad}'
                | '\u{0600}'..='\u{0605}'
                | '\u{061c}'
                | '\u{06dd}'
                | '\u{070f}'
                | '\u{0890}'..='\u{0891}'
                | '\u{08e2}'
                | '\u{180e}'
                | '\u{200b}'..='\u{200f}'
                | '\u{202a}'..='\u{202e}'
                | '\u{2060}'..='\u{2064}'
                | '\u{2066}'..='\u{206f}'
                | '\u{feff}'
                | '\u{fff9}'..='\u{fffb}'
                | '\u{110bd}'
                | '\u{110cd}'
                | '\u{13430}'..='\u{1343f}'
                | '\u{1bca0}'..='\u{1bca3}'
                | '\u{1d173}'..='\u{1d17a}'
                | '\u{e0001}'
                | '\u{e0020}'..='\u{e007f}'
        )
}

/// Only trades with several of one item say how many. Without it, it is one.
fn trailing_amount(reader: &mut Reader) -> Option<i64> {
    if reader.is_empty() {
        return Some(1);
    }
    reader.read_i32().ok().map(i64::from)
}

/// Decode an inventory command body. The client sends an empty body to ask
/// for a fresh snapshot, so an empty input is not a command.
pub fn inventory(payload: &[u8]) -> Option<Command> {
    if payload.is_empty() {
        return None;
    }
    let mut reader = Reader::new(payload);
    let tag = reader.read_u8().ok()?;
    let rev = reader.read_i64().ok()?;
    let mut command = Command {
        rev: Some(rev),
        ..Command::default()
    };
    match tag {
        0 => {
            command.action = Some("pickup".to_string());
            command.drop_id = reader.read_i64().ok()?;
        }
        1 => command.action = Some("pickup_nearby".to_string()),
        2 => {
            command.action = Some("bank_item".to_string());
            command.bank = Some(reader.read_string().ok()?);
            command.src = reader.read_string().ok()?;
            command.dest = reader.read_string().ok()?;
            command.uid = reader.read_i64().ok()?;
            command.from = reader.read_i32().ok()?;
            command.to = reader.read_i32().ok()?;
        }
        3 => {
            command.action = Some("bank_gold".to_string());
            command.bank = Some(reader.read_string().ok()?);
            command.deposit = Some(reader.read_u8().ok()? == 1);
            command.amount = reader.read_i64().ok()?;
        }
        4 => {
            command.action = Some("mill_wood".to_string());
            command.station = reader.read_i32().ok()?;
        }
        5 => {
            command.action = Some("smelt_ore".to_string());
            command.station = reader.read_i32().ok()?;
        }
        6 => {
            command.action = Some("refine_essence".to_string());
            command.station = reader.read_i32().ok()?;
        }
        7 => {
            command.action = Some("buy".to_string());
            command.station = reader.read_i32().ok()?;
            command.shop = Some(reader.read_string().ok()?);
            command.offer = Some(reader.read_string().ok()?);
            command.dest = reader.read_string().ok()?;
            command.amount = trailing_amount(&mut reader)?;
        }
        8 => {
            command.action = Some("sell".to_string());
            command.station = reader.read_i32().ok()?;
            command.shop = Some(reader.read_string().ok()?);
            command.src = reader.read_string().ok()?;
            command.uid = reader.read_i64().ok()?;
            command.price = reader.read_i32().ok()?;
            command.amount = trailing_amount(&mut reader)?;
        }
        9 => {
            command.action = Some("craft".to_string());
            command.station = reader.read_i32().ok()?;
            command.offer = Some(reader.read_string().ok()?);
            command.dest = reader.read_string().ok()?;
        }
        10 => {
            command.action = Some("refine".to_string());
            command.station = reader.read_i32().ok()?;
            command.offer = Some(reader.read_string().ok()?);
            command.dest = reader.read_string().ok()?;
        }
        11 => {
            command.action = Some("drop".to_string());
            command.src = reader.read_string().ok()?;
            command.uid = reader.read_i64().ok()?;
        }
        12 => {
            command.action = Some("split".to_string());
            command.src = reader.read_string().ok()?;
            command.uid = reader.read_i64().ok()?;
            command.amount = reader.read_i64().ok()?;
        }
        13 | 14 | 15 => {
            command.action = Some(
                match tag {
                    13 => "move",
                    14 => "equip",
                    _ => "unequip",
                }
                .to_string(),
            );
            command.src = reader.read_string().ok()?;
            command.dest = reader.read_string().ok()?;
            command.uid = reader.read_i64().ok()?;
        }
        16 => command.action = Some("market_quotes".to_string()),
        17 => {
            command.action = Some("auction_edit".to_string());
            command.id = reader.read_i32().ok()?;
            command.price = reader.read_i32().ok()?;
            command.count = reader.read_i32().ok()?;
        }
        18 => {
            command.action = Some("auction_create".to_string());
            command.src = reader.read_string().ok()?;
            command.uid = reader.read_i64().ok()?;
            command.key = reader.read_string().ok()?;
            command.tier = reader.read_i32().ok()?;
            command.sell = Some(reader.read_u8().ok()? == 1);
            command.count = reader.read_i32().ok()?;
            command.price = reader.read_i32().ok()?;
        }
        19 => {
            command.action = Some("auction_cancel".to_string());
            command.id = reader.read_i32().ok()?;
        }
        20 => {
            command.action = Some("auction_fill".to_string());
            command.id = reader.read_i32().ok()?;
            command.count = reader.read_i32().ok()?;
        }
        21 => {
            command.action = Some("chest_take".to_string());
            command.id = reader.read_i32().ok()?;
            command.uid = reader.read_i64().ok()?;
            command.dest = reader.read_string().ok()?;
        }
        22 | 23 => {
            command.action = Some(
                if tag == 22 {
                    "chest_take_all"
                } else {
                    "chest_close"
                }
                .to_string(),
            );
            command.id = reader.read_i32().ok()?;
        }
        _ => return None,
    }
    reader.is_empty().then_some(command)
}

/// Test-only encoders mirror the client's request layouts.
#[cfg(test)]
pub(crate) mod encode {
    use super::*;
    use crate::protocol::binary::Writer;

    fn text(writer: &mut Writer, value: &str) {
        writer.write_string(value).unwrap();
    }

    pub(crate) fn open_npc(npc: i32) -> Vec<u8> {
        let mut writer = Writer::new();
        writer.write_i32(npc);
        writer.into_bytes()
    }

    pub(crate) fn chat(line: &str) -> Vec<u8> {
        let mut writer = Writer::new();
        text(&mut writer, line);
        writer.into_bytes()
    }

    pub(crate) fn quest(quest: &str, npc: i32, rev: i32) -> Vec<u8> {
        let mut writer = Writer::new();
        text(&mut writer, quest);
        writer.write_i32(npc);
        writer.write_i32(rev);
        writer.into_bytes()
    }

    pub(crate) fn history(key: &str, tier: i32, days: i32) -> Vec<u8> {
        let mut writer = Writer::new();
        text(&mut writer, key);
        writer.write_i32(tier);
        writer.write_i32(days);
        writer.into_bytes()
    }

    pub(crate) fn social(
        action: &str,
        id: i32,
        slot: Option<&str>,
        uid: i64,
        gold: i64,
        version: i64,
    ) -> Vec<u8> {
        let tag = match action {
            "inspect" => 0,
            "invite" => 1,
            "accept" => 2,
            "decline" => 3,
            "leave" => 4,
            "trade" => 5,
            "offer" => 6,
            "confirm" => 7,
            "cancel" => 8,
            "exchange" => 9,
            action => panic!("unknown social action {action}"),
        };
        let mut writer = Writer::new();
        writer.write_u8(tag);
        writer.write_i32(id);
        match slot {
            Some(slot) => {
                writer.write_u8(1);
                text(&mut writer, slot);
            }
            None => writer.write_u8(0),
        }
        writer.write_i64(uid);
        writer.write_i64(gold);
        writer.write_i64(version);
        writer.into_bytes()
    }

    pub(crate) fn guild(action: &str, id: i64, amount: i64, a: &str, b: &str) -> Vec<u8> {
        let tag = GUILD_ACTIONS.iter().position(|name| *name == action);
        let mut writer = Writer::new();
        writer.write_u8(tag.expect("guild action") as u8);
        writer.write_i64(id);
        writer.write_i64(amount);
        text(&mut writer, a);
        text(&mut writer, b);
        writer.into_bytes()
    }

    pub(crate) fn inventory(command: &Command) -> Vec<u8> {
        let action = command.action.as_deref().expect("action");
        let tag = match action {
            "pickup" => 0,
            "pickup_nearby" => 1,
            "bank_item" => 2,
            "bank_gold" => 3,
            "mill_wood" => 4,
            "smelt_ore" => 5,
            "refine_essence" => 6,
            "buy" => 7,
            "sell" => 8,
            "craft" => 9,
            "refine" => 10,
            "drop" => 11,
            "split" => 12,
            "move" => 13,
            "equip" => 14,
            "unequip" => 15,
            "market_quotes" => 16,
            "auction_edit" => 17,
            "auction_create" => 18,
            "auction_cancel" => 19,
            "auction_fill" => 20,
            "chest_take" => 21,
            "chest_take_all" => 22,
            "chest_close" => 23,
            action => panic!("unknown inventory action {action}"),
        };
        let mut writer = Writer::new();
        writer.write_u8(tag);
        writer.write_i64(command.rev.expect("rev"));
        match tag {
            0 => writer.write_i64(command.drop_id),
            1 | 16 => {}
            2 => {
                text(&mut writer, command.bank.as_deref().unwrap_or(""));
                text(&mut writer, &command.src);
                text(&mut writer, &command.dest);
                writer.write_i64(command.uid);
                writer.write_i32(command.from);
                writer.write_i32(command.to);
            }
            3 => {
                text(&mut writer, command.bank.as_deref().unwrap_or(""));
                writer.write_u8(u8::from(command.deposit.unwrap_or(false)));
                writer.write_i64(command.amount);
            }
            4..=6 => writer.write_i32(command.station),
            7 => {
                writer.write_i32(command.station);
                text(&mut writer, command.shop.as_deref().unwrap_or(""));
                text(&mut writer, command.offer.as_deref().unwrap_or(""));
                text(&mut writer, &command.dest);
                if command.amount > 0 {
                    writer.write_i32(command.amount as i32);
                }
            }
            8 => {
                writer.write_i32(command.station);
                text(&mut writer, command.shop.as_deref().unwrap_or(""));
                text(&mut writer, &command.src);
                writer.write_i64(command.uid);
                writer.write_i32(command.price);
                if command.amount > 0 {
                    writer.write_i32(command.amount as i32);
                }
            }
            9 | 10 => {
                writer.write_i32(command.station);
                text(&mut writer, command.offer.as_deref().unwrap_or(""));
                text(&mut writer, &command.dest);
            }
            11 => {
                text(&mut writer, &command.src);
                writer.write_i64(command.uid);
            }
            12 => {
                text(&mut writer, &command.src);
                writer.write_i64(command.uid);
                writer.write_i64(command.amount);
            }
            13..=15 => {
                text(&mut writer, &command.src);
                text(&mut writer, &command.dest);
                writer.write_i64(command.uid);
            }
            17 => {
                writer.write_i32(command.id);
                writer.write_i32(command.price);
                writer.write_i32(command.count);
            }
            18 => {
                text(&mut writer, &command.src);
                writer.write_i64(command.uid);
                text(&mut writer, &command.key);
                writer.write_i32(command.tier);
                writer.write_u8(u8::from(command.sell.unwrap_or(false)));
                writer.write_i32(command.count);
                writer.write_i32(command.price);
            }
            19 | 22 | 23 => writer.write_i32(command.id),
            21 => {
                writer.write_i32(command.id);
                writer.write_i64(command.uid);
                text(&mut writer, &command.dest);
            }
            20 => {
                writer.write_i32(command.id);
                writer.write_i32(command.count);
            }
            _ => unreachable!(),
        }
        writer.into_bytes()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::binary::Writer;

    fn body(build: impl FnOnce(&mut Writer)) -> Vec<u8> {
        let mut writer = Writer::new();
        build(&mut writer);
        writer.into_bytes()
    }

    #[test]
    fn social_request_uses_action_tags_and_rejects_trailing_bytes() {
        let payload = body(|writer| {
            writer.write_u8(6);
            writer.write_i32(2);
            writer.write_u8(1);
            writer.write_string("0").unwrap();
            writer.write_i64(9);
            writer.write_i64(30);
            writer.write_i64(4);
        });
        let request = social(&payload).unwrap().unwrap();
        assert_eq!(request.action.as_deref(), Some("offer"));
        assert_eq!(request.id, 2);
        assert_eq!(request.slot.as_deref(), Some("0"));
        assert_eq!(request.uid, 9);
        assert_eq!(request.gold, 30);
        assert_eq!(request.version, 4);
        let mut trailing = payload.clone();
        trailing.push(0);
        assert!(social(&trailing).is_err());
        assert!(social(&[9]).is_err());
        assert!(social(&[]).unwrap().is_none());
    }

    #[test]
    fn npc_and_quest_bodies_round_trip() {
        assert_eq!(open_npc(&encode::open_npc(17)), Some(17));
        assert!(open_npc(&[0, 0, 0]).is_none());
        let payload = encode::quest("first_steps", 17, 4);
        let request = quest(&payload).unwrap();
        assert_eq!(request.quest, "first_steps");
        assert_eq!(request.npc, 17);
        assert_eq!(request.rev, 4);
        assert!(quest(&payload[..payload.len() - 1]).is_none());
    }

    #[test]
    fn chat_body_is_a_length_prefixed_string() {
        let payload = encode::chat("party hello");
        assert_eq!(chat(&payload).as_deref(), Some("party hello"));
        assert!(chat(&[]).is_none());
        assert!(chat(&[0]).is_none());
        let mut trailing = payload.clone();
        trailing.push(0);
        assert!(chat(&trailing).is_none());

        let mut long = Writer::new();
        long.write_u16(1100);
        long.write_bytes(&vec![b'a'; 1100]);
        assert_eq!(chat(&long.into_bytes()).unwrap().len(), 1100);
    }

    #[test]
    fn inventory_tag_fields_round_trip() {
        let payload = body(|writer| {
            writer.write_u8(18);
            writer.write_i64(77);
            writer.write_string("s0").unwrap();
            writer.write_i64(900);
            writer.write_string("iron_sword").unwrap();
            writer.write_i32(2);
            writer.write_u8(1);
            writer.write_i32(3);
            writer.write_i32(400);
        });
        let command = inventory(&payload).unwrap();
        assert_eq!(command.action.as_deref(), Some("auction_create"));
        assert_eq!(command.rev, Some(77));
        assert_eq!(command.src, "s0");
        assert_eq!(command.uid, 900);
        assert_eq!(command.key, "iron_sword");
        assert_eq!(command.tier, 2);
        assert_eq!(command.sell, Some(true));
        assert_eq!(command.count, 3);
        assert_eq!(command.price, 400);

        let bank = body(|writer| {
            writer.write_u8(2);
            writer.write_i64(77);
            writer.write_string("bank").unwrap();
            writer.write_string("0").unwrap();
            writer.write_string("").unwrap();
            writer.write_i64(5);
            writer.write_i32(0);
            writer.write_i32(1);
        });
        let command = inventory(&bank).unwrap();
        assert_eq!(command.action.as_deref(), Some("bank_item"));
        assert_eq!(command.bank.as_deref(), Some("bank"));
        assert_eq!(command.from, 0);
        assert_eq!(command.to, 1);
        assert!(inventory(&[]).is_none());
        assert!(inventory(&[255]).is_none());
    }
}
