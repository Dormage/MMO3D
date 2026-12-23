//! `SOCIAL_UPDATE`: party rosters, trades, invites, and inspect replies.

use std::collections::BTreeMap;

use crate::game::models::inventory::BagItem;
use crate::game::services::social::Offer;
use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;
use super::fields::write_item;
use super::write_binary;

#[derive(Debug)]
pub enum SocialUpdate<'a> {
    Party {
        members: Vec<String>,
    },
    Trade {
        id: i64,
        name: String,
        version: i64,
        mine: &'a Offer,
        theirs: &'a Offer,
        ready: bool,
        peer_ready: bool,
    },
    Closed {
        message: String,
    },
    Invite {
        id: i64,
        name: String,
    },
    Inspect {
        player: Option<i64>,
        name: String,
        stats: BTreeMap<String, i64>,
        gear: BTreeMap<String, BagItem>,
    },
}

impl NetEncodable for SocialUpdate<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::SocialUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            match self {
                Self::Party { members } => {
                    writer.write_u8(0);
                    writer.write_u16_list_len(members.len())?;
                    for member in members {
                        writer.write_string(member)?;
                    }
                }
                Self::Trade {
                    id,
                    name,
                    version,
                    mine,
                    theirs,
                    ready,
                    peer_ready,
                } => {
                    writer.write_u8(1);
                    writer.write_i32(*id as i32);
                    writer.write_string(name)?;
                    writer.write_i64(*version);
                    write_offer(writer, mine)?;
                    write_offer(writer, theirs)?;
                    writer.write_u8(u8::from(*ready));
                    writer.write_u8(u8::from(*peer_ready));
                }
                Self::Closed { message } => {
                    writer.write_u8(2);
                    writer.write_string(message)?;
                }
                Self::Invite { id, name } => {
                    writer.write_u8(3);
                    writer.write_i32(*id as i32);
                    writer.write_string(name)?;
                }
                Self::Inspect {
                    player,
                    name,
                    stats,
                    gear,
                } => {
                    writer.write_u8(4);
                    match player {
                        Some(player) => {
                            writer.write_u8(1);
                            writer.write_i32(*player as i32);
                        }
                        None => writer.write_u8(0),
                    }
                    writer.write_string(name)?;
                    writer.write_u16_list_len(stats.len())?;
                    for (stat, value) in stats {
                        writer.write_string(stat)?;
                        writer.write_i64(*value);
                    }
                    writer.write_u16_list_len(gear.len())?;
                    for (slot, item) in gear {
                        writer.write_string(slot)?;
                        write_item(writer, item)?;
                    }
                }
            }
            Ok(())
        })
    }
}

fn write_offer(
    writer: &mut crate::protocol::binary::Writer,
    offer: &Offer,
) -> Result<(), ProtocolError> {
    let mut flags = 0u8;
    if offer.slot.is_some() {
        flags |= 1;
    }
    if offer.item.is_some() {
        flags |= 2;
    }
    writer.write_u8(flags);
    if let Some(slot) = &offer.slot {
        writer.write_string(slot)?;
    }
    if let Some(item) = &offer.item {
        write_item(writer, item)?;
    }
    writer.write_i64(offer.gold);
    writer.write_i64(offer.revision);
    Ok(())
}
