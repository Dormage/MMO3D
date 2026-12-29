//! `GUILD_UPDATE`: the guild window. Only sent to clients that asked for it.

use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};
use crate::storage::guild::{Card, Home, LogRow, Membership, Pending, Stored};

use super::fields::write_item;
use super::{NetEncodable, write_binary};

#[derive(Debug)]
pub enum GuildUpdate {
    /// Everything about the player's guild except the bank, or their open
    /// invitations and applications when they have none.
    Home {
        me: Option<Membership>,
        home: Home,
        online: Vec<i64>,
        now: i64,
    },
    Bank {
        me: Membership,
        gold: i64,
        items: Vec<Stored>,
        /// Items and gold only move beside the banker.
        near: bool,
    },
    Log(Vec<LogRow>),
    Directory(Vec<Card>),
    /// The answer to the last action, shown inside the window.
    Notice {
        ok: bool,
        text: String,
    },
}

impl NetEncodable for GuildUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::GuildUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            match self {
                Self::Home {
                    me,
                    home,
                    online,
                    now,
                } => {
                    writer.write_u8(0);
                    writer.write_i64(*now);
                    writer.write_u8(u8::from(me.is_some()));
                    if let Some(me) = me {
                        write_place(writer, me)?;
                    }
                    writer.write_string(&home.motd)?;
                    writer.write_i64(home.rename_at);
                    writer.write_u16_list_len(home.members.len())?;
                    for member in &home.members {
                        writer.write_i32(member.id as i32);
                        writer.write_string(&member.name)?;
                        writer.write_u8(member.role);
                        writer.write_u8(u8::from(member.deposit));
                        writer.write_u8(u8::from(member.withdraw));
                        writer.write_u8(member.tier as u8);
                        writer.write_u8(u8::from(online.contains(&member.id)));
                        writer.write_i64(member.seen);
                        writer.write_i64(member.joined);
                    }
                    write_pending(writer, &home.invites)?;
                    write_pending(writer, &home.applications)?;
                    writer.write_i32(home.mail as i32);
                }
                Self::Bank {
                    me,
                    gold,
                    items,
                    near,
                } => {
                    writer.write_u8(1);
                    write_place(writer, me)?;
                    writer.write_i64(*gold);
                    writer.write_u8(u8::from(*near));
                    writer.write_u16_list_len(items.len())?;
                    for row in items {
                        writer.write_u8(row.slot as u8);
                        writer.write_u8(u8::from(row.locked));
                        writer.write_string(&row.owner)?;
                        write_item(writer, &row.item)?;
                    }
                }
                Self::Log(rows) => {
                    writer.write_u8(2);
                    writer.write_u16_list_len(rows.len())?;
                    for row in rows {
                        writer.write_string(&row.name)?;
                        writer.write_u8(u8::from(row.deposit));
                        writer.write_string(&row.key)?;
                        writer.write_u8(row.tier as u8);
                        writer.write_i64(row.amount);
                        writer.write_i64(row.at);
                    }
                }
                Self::Directory(rows) => {
                    writer.write_u8(3);
                    writer.write_u16_list_len(rows.len())?;
                    for row in rows {
                        writer.write_i64(row.id);
                        writer.write_string(&row.name)?;
                        writer.write_string(&row.tag)?;
                        writer.write_u8(row.members as u8);
                        writer.write_u8(u8::from(row.applied));
                    }
                }
                Self::Notice { ok, text } => {
                    writer.write_u8(4);
                    writer.write_u8(u8::from(*ok));
                    writer.write_string(text)?;
                }
            }
            Ok(())
        })
    }
}

fn write_place(writer: &mut Writer, me: &Membership) -> Result<(), ProtocolError> {
    writer.write_i64(me.guild);
    writer.write_string(&me.name)?;
    writer.write_string(&me.tag)?;
    writer.write_u8(me.role);
    writer.write_u8(u8::from(me.deposit));
    writer.write_u8(u8::from(me.withdraw));
    Ok(())
}

fn write_pending(writer: &mut Writer, rows: &[Pending]) -> Result<(), ProtocolError> {
    writer.write_u16_list_len(rows.len())?;
    for row in rows {
        writer.write_i64(row.id);
        writer.write_string(&row.name)?;
        writer.write_string(&row.note)?;
        writer.write_i64(row.until);
    }
    Ok(())
}
