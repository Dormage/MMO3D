//! `INVENTORY_UPDATE`: full bag snapshots and auction receipts.

use std::collections::BTreeMap;

use crate::game::models::inventory::{Bag, BagItem, Drop};
use crate::game::models::nav::Point;
use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};

use super::fields::write_item;
use super::{NetEncodable, write_binary};

#[derive(Debug, Clone, Copy)]
pub enum InventoryUpdate<'a> {
    Snapshot {
        bag: &'a Bag,
        message: &'a str,
        quotes: Option<&'a BTreeMap<String, i64>>,
    },
    Receipt {
        bag: &'a Bag,
        left: i32,
        paid: i64,
    },
}

impl NetEncodable for InventoryUpdate<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::InventoryUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| match self {
            Self::Snapshot {
                bag,
                message,
                quotes,
            } => {
                writer.write_u8(0);
                write_bag(writer, bag)?;
                writer.write_string(message)?;
                match quotes {
                    Some(quotes) => {
                        writer.write_u8(1);
                        writer.write_u16_list_len(quotes.len())?;
                        for (key, value) in *quotes {
                            writer.write_string(key)?;
                            writer.write_i64(*value);
                        }
                    }
                    None => writer.write_u8(0),
                }
                Ok(())
            }
            Self::Receipt { bag, left, paid } => {
                writer.write_u8(1);
                write_bag(writer, bag)?;
                writer.write_i32(*left);
                writer.write_i64(*paid);
                Ok(())
            }
        })
    }
}

fn write_bag(writer: &mut Writer, bag: &Bag) -> Result<(), ProtocolError> {
    writer.write_i64(bag.rev);
    writer.write_i64(bag.serial);
    writer.write_i64(bag.gold);
    writer.write_i64(bag.bank_gold);
    writer.write_i64(bag.milled_at);
    let mut flags = 0u8;
    if bag.mill_yield.is_some() {
        flags |= 1;
    }
    if bag.metal_yield.is_some() {
        flags |= 2;
    }
    if bag.essence_yield.is_some() {
        flags |= 4;
    }
    writer.write_u8(flags);
    write_yield(writer, bag.mill_yield.as_deref())?;
    write_yield(writer, bag.metal_yield.as_deref())?;
    write_yield(writer, bag.essence_yield.as_deref())?;
    write_items(writer, &bag.slots)?;
    write_items(writer, &bag.vault)?;
    writer.write_u16_list_len(bag.drops.len())?;
    for (id, drop) in &bag.drops {
        writer.write_i64(*id);
        write_drop(writer, drop)?;
    }
    Ok(())
}

fn write_yield(writer: &mut Writer, values: Option<&[i32]>) -> Result<(), ProtocolError> {
    let Some(values) = values else {
        return Ok(());
    };
    writer.write_u16_list_len(values.len())?;
    for value in values {
        writer.write_i32(*value);
    }
    Ok(())
}

fn write_items(
    writer: &mut Writer,
    items: &indexmap::IndexMap<String, BagItem>,
) -> Result<(), ProtocolError> {
    writer.write_u16_list_len(items.len())?;
    for (slot, item) in items {
        writer.write_string(slot)?;
        write_item(writer, item)?;
    }
    Ok(())
}

fn write_drop(writer: &mut Writer, drop: &Drop) -> Result<(), ProtocolError> {
    match &drop.item {
        Some(item) => {
            writer.write_u8(1);
            write_item(writer, item)?;
        }
        None => writer.write_u8(0),
    }
    writer.write_string(&drop.region)?;
    write_point(writer, &drop.point);
    write_point(writer, &drop.anchor);
    writer.write_i64(drop.expires);
    writer.write_i32(drop.gold);
    Ok(())
}

fn write_point(writer: &mut Writer, point: &Point) {
    writer.write_i32(point.x);
    writer.write_i32(point.height);
    writer.write_i32(point.y);
}
