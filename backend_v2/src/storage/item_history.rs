//! Port of `ItemHistory`. Every call runs inside the caller's transaction so a
//! stale inventory revision or a market price change rolls back the whole bag
//! save.

use std::collections::HashMap;

use anyhow::{Context, bail};
use rusqlite::{Connection, OptionalExtension, params};
use serde_json::Value;

use crate::storage::store::{character_name, username};

const SECTIONS: [&str; 3] = ["slots", "vault", "drops"];

/// Items tracked by their `instanceId`, keyed by that id.
fn items(bag: &Value) -> anyhow::Result<HashMap<String, Value>> {
    let Some(bag) = bag.as_object() else {
        bail!("Inventory snapshot is not an object");
    };
    let mut result = HashMap::new();
    for section in SECTIONS {
        let Some(value) = bag.get(section) else {
            continue;
        };
        let Some(entries) = value.as_object() else {
            bail!("Inventory section {section} is not an object");
        };
        for entry in entries.values() {
            let mut item = entry
                .as_object()
                .ok_or_else(|| anyhow::anyhow!("Inventory item is not an object"))?;
            if section == "drops" {
                let Some(drop) = item.get("item") else {
                    continue;
                };
                if drop.is_null() {
                    continue;
                }
                item = drop
                    .as_object()
                    .ok_or_else(|| anyhow::anyhow!("Drop item is not an object"))?;
            }
            let Some(instance) = item.get("instanceId") else {
                continue;
            };
            let uuid = gson_string(instance)?;
            if result.insert(uuid, Value::Object(item.clone())).is_some() {
                bail!("Duplicate crafted item");
            }
        }
    }
    Ok(result)
}

/// Track a crafted item and every ownership change between two inventory
/// snapshots. Callers hold the write transaction.
pub(crate) fn save(
    connection: &Connection,
    character_id: i64,
    before: &Value,
    after: &Value,
    reason: &str,
    now: i64,
) -> anyhow::Result<()> {
    let mut old = items(before)?;
    for (uuid, item) in items(after)? {
        let Some(prior) = old.remove(&uuid) else {
            if reason == "craft" {
                let key = gson_string(field(&item, "key")?)?;
                let tier = gson_int(field(&item, "tier")?)?;
                let creator = character_name(connection, character_id)?;
                if creator != gson_string(field(&item, "craftedBy")?)? {
                    bail!("Crafted item creator mismatch");
                }
                connection.execute(
                    "INSERT INTO item_instances
                     (id,item_key,tier,creator_character_id,crafted_by,owner_id,created_ms)
                     VALUES(?1,?2,?3,?4,?5,?6,?7)",
                    params![uuid, key, tier, character_id, creator, character_id, now],
                )?;
                log(connection, &uuid, Some(character_id), reason, now)?;
            } else {
                if reason == "chest_loot" {
                    from_chest(connection, &uuid, character_id, now)?;
                }
                let exists = connection
                    .query_row(
                        "SELECT 1 FROM item_instances
                         WHERE id=?1 AND owner_id IS ?2 AND item_key=?3 AND tier=?4 AND crafted_by=?5",
                        params![
                            uuid,
                            character_id,
                            gson_string(field(&item, "key")?)?,
                            gson_int(field(&item, "tier")?)?,
                            gson_string(field(&item, "craftedBy")?)?,
                        ],
                        |_| Ok(()),
                    )
                    .optional()?
                    .is_some();
                if !exists {
                    bail!("Unknown item or owner");
                }
            }
            continue;
        };
        if prior != item {
            bail!("Crafted item changed identity");
        }
    }

    // Escrow keeps the seller as owner. Auction settlement, direct trades
    // and the guild bank record the actual handoff themselves.
    if !["auction_settlement", "direct_trade", "guild_bank"].contains(&reason) {
        let drops = before
            .get("drops")
            .and_then(Value::as_object)
            .map(|drops| drops.values().collect::<Vec<_>>());
        for (uuid, item) in &old {
            let mut end = reason;
            if reason != "death"
                && let Some(drops) = &drops
            {
                for drop in drops {
                    let drop_item = drop
                        .as_object()
                        .and_then(|drop| drop.get("item"))
                        .and_then(Value::as_object);
                    if drop_item == item.as_object() {
                        end = "expire_drops";
                    }
                }
            }
            transfer(connection, uuid, Some(character_id), None, end, now)?;
        }
    }
    Ok(())
}

/// Change an instance's owner and append an ownership row.
pub(crate) fn transfer(
    connection: &Connection,
    uuid: &str,
    seller: Option<i64>,
    buyer: Option<i64>,
    reason: &str,
    now: i64,
) -> anyhow::Result<()> {
    let changed = connection.execute(
        "UPDATE item_instances SET owner_id=?1 WHERE id=?2 AND owner_id IS ?3",
        params![buyer, uuid, seller],
    )?;
    if changed != 1 {
        bail!("Crafted item owner mismatch");
    }
    log(connection, uuid, buyer, reason, now)
}

/// Hand an item to the player who took it from an opened chest. Its last entry
/// must be the opening, so a destroyed item can never come back.
fn from_chest(connection: &Connection, uuid: &str, id: i64, now: i64) -> anyhow::Result<()> {
    let last: Option<String> = connection
        .query_row(
            "SELECT reason FROM item_ownership WHERE instance_id=?1 ORDER BY sequence DESC LIMIT 1",
            [uuid],
            |row| row.get(0),
        )
        .optional()?;
    if last.as_deref() != Some("chest_opened") {
        bail!("Item is not in a chest");
    }
    transfer(connection, uuid, None, Some(id), "chest_loot", now)
}

pub(crate) fn log(
    connection: &Connection,
    uuid: &str,
    owner: Option<i64>,
    reason: &str,
    now: i64,
) -> anyhow::Result<()> {
    let name = match owner {
        Some(id) => Some(username(connection, id)?),
        None => None,
    };
    connection.execute(
        "INSERT INTO item_ownership(instance_id,character_id,username,reason,changed_ms)
         VALUES(?1,?2,?3,?4,?5)",
        params![uuid, owner, name, reason, now],
    )?;
    Ok(())
}

fn field<'a>(item: &'a Value, name: &str) -> anyhow::Result<&'a Value> {
    item.get(name)
        .with_context(|| format!("Crafted item is missing {name}"))
}

/// Gson `JsonElement.getAsString` for primitives.
fn gson_string(value: &Value) -> anyhow::Result<String> {
    match value {
        Value::String(text) => Ok(text.clone()),
        Value::Number(number) => Ok(number.to_string()),
        Value::Bool(flag) => Ok(flag.to_string()),
        _ => bail!("Expected a JSON primitive"),
    }
}

/// Gson `JsonElement.getAsInt`, which parses numeric strings and truncates
/// floating values.
fn gson_int(value: &Value) -> anyhow::Result<i64> {
    match value {
        Value::Number(number) => {
            if let Some(integer) = number.as_i64() {
                Ok(integer)
            } else if let Some(integer) = number.as_u64() {
                Ok(integer as i64)
            } else {
                Ok(number.as_f64().unwrap_or(0.0) as i64)
            }
        }
        Value::String(text) => text
            .parse::<i64>()
            .with_context(|| format!("{text:?} is not an integer")),
        _ => bail!("Expected a JSON number"),
    }
}
