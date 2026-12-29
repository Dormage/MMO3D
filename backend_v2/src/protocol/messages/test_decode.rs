//! Test-only decoders for the binary wire layouts. They rebuild the JSON
//! shapes the old wire format used so existing assertions stay meaningful.

use serde_json::{Map, Value, json};

use crate::protocol::ProtocolError;
use crate::protocol::binary::Reader;

pub fn combat_frame(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    let tick = reader.read_i64()?;
    let resource_count = reader.read_u16()?;
    let resources_present =
        resource_count != crate::protocol::messages::combat_update::RESOURCES_UNCHANGED;
    let mut resources = Vec::new();
    if resources_present {
        resources.reserve(usize::from(resource_count));
        for _ in 0..resource_count {
            let id = reader.read_i64()?;
            let kind = reader.read_string()?;
            let site = reader.read_i32()?;
            let hp = reader.read_i32()?;
            let worker = reader.read_i64()?;
            let start = reader.read_i64()?;
            let contact = reader.read_i64()?;
            let mut coords = Vec::with_capacity(3);
            for _ in 0..3 {
                coords.push(reader.read_i32()?);
            }
            resources.push(json!({
                "id": id,
                "kind": kind,
                "site": site,
                "hp": hp,
                "worker": worker,
                "start": start,
                "contact": contact,
                "coords": coords,
            }));
        }
    }
    let heroes = read_statuses(&mut reader)?;
    let monsters = read_statuses(&mut reader)?;
    let events = read_array(&mut reader, |reader| {
        let kind = reader.read_string()?;
        let from = reader.read_i32()?;
        let to = reader.read_i32()?;
        let key = reader.read_string()?;
        let amount = reader.read_i64()?;
        Ok(json!([kind, from, to, key, amount]))
    })?;
    let cooldowns = read_map(&mut reader, |reader| {
        let key = reader.read_string()?;
        let until = reader.read_i64()?;
        Ok((key, Value::from(until)))
    })?;
    let gcd = reader.read_i64()?;
    let message = reader.read_string()?;
    let opponent = reader.read_i32()?;
    let invited = reader.read_u8()? != 0;
    let duel = reader.read_u8()? != 0;
    let duel_ready = reader.read_i64()?;
    let opponent_name = reader.read_string()?;
    let pvp = reader.read_u8()? != 0;
    let inspected = reader.read_i32()?;
    let engagement = reader.read_u8()?;
    let foes = read_array(&mut reader, |reader| Ok(Value::from(reader.read_i32()?)))?;
    let duel_area = if duel && !reader.is_empty() {
        json!({
            "center": [reader.read_i32()?, reader.read_i32()?, reader.read_i32()?],
            "radius": reader.read_i32()?,
            "leave": reader.read_i64()?,
            "rivalLeave": reader.read_i64()?,
        })
    } else {
        Value::Null
    };
    Ok(json!({
        "tick": tick,
        "resourcesPresent": resources_present,
        "resources": resources,
        "heroes": heroes,
        "monsters": monsters,
        "events": events,
        "cooldowns": cooldowns,
        "gcd": gcd,
        "message": message,
        "opponent": opponent,
        "invited": invited,
        "duel": duel,
        "duelReady": duel_ready,
        "opponentName": opponent_name,
        "pvp": pvp,
        "inspected": inspected,
        "engagement": engagement,
        "foes": foes,
        "duelArea": duel_area,
    }))
}

fn read_statuses(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let count = usize::from(reader.read_u16()?);
    let mut statuses = Map::new();
    for _ in 0..count {
        let id = reader.read_i32()?;
        statuses.insert(id.to_string(), read_status(reader)?);
    }
    Ok(Value::Object(statuses))
}

fn read_status(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let hp = reader.read_i32()?;
    let max = reader.read_i32()?;
    let target = reader.read_i64()?;
    let flags = reader.read_u8()?;
    let name = if flags & 1 != 0 {
        Some(reader.read_string()?)
    } else {
        None
    };
    let effects = read_map(reader, |reader| {
        let key = reader.read_string()?;
        let effect = read_effect(reader)?;
        Ok((key, effect))
    })?;
    let cast = if flags & 2 != 0 {
        Some(read_cast(reader)?)
    } else {
        None
    };
    let windup = if flags & 4 != 0 {
        Some(read_windup(reader)?)
    } else {
        None
    };
    let hostile = if flags & 8 != 0 {
        Some(reader.read_u8()? != 0)
    } else {
        None
    };
    let mut status = Map::new();
    status.insert("hp".to_string(), Value::from(hp));
    status.insert("max".to_string(), Value::from(max));
    status.insert("target".to_string(), Value::from(target));
    if let Some(name) = name {
        status.insert("name".to_string(), Value::from(name));
    }
    status.insert("effects".to_string(), effects);
    if let Some(cast) = cast {
        status.insert("cast".to_string(), cast);
    }
    if let Some(windup) = windup {
        status.insert("windup".to_string(), windup);
    }
    if let Some(hostile) = hostile {
        status.insert("hostile".to_string(), Value::from(hostile));
    }
    Ok(Value::Object(status))
}

fn read_effect(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    Ok(json!({
        "count": reader.read_i32()?,
        "tier": reader.read_i32()?,
        "source": reader.read_i64()?,
        "absorbed": reader.read_i32()?,
        "end": reader.read_i64()?,
        "next": reader.read_i64()?,
    }))
}

fn read_cast(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    Ok(json!({
        "slot": reader.read_i32()?,
        "key": reader.read_string()?,
        "victim": reader.read_i64()?,
        "start": reader.read_i64()?,
        "end": reader.read_i64()?,
    }))
}

fn read_windup(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let key = reader.read_string()?;
    let victim = reader.read_i64()?;
    let start = reader.read_i64()?;
    let end = reader.read_i64()?;
    let reach = reader.read_f64()?;
    let yaw = if reader.read_u8()? != 0 {
        Some(reader.read_f64()?)
    } else {
        None
    };
    let mut value = Map::new();
    value.insert("key".to_string(), Value::from(key));
    value.insert("victim".to_string(), Value::from(victim));
    value.insert("start".to_string(), Value::from(start));
    value.insert("end".to_string(), Value::from(end));
    value.insert("reach".to_string(), Value::from(reach));
    if let Some(yaw) = yaw {
        value.insert("yaw".to_string(), Value::from(yaw));
    }
    Ok(Value::Object(value))
}

fn read_array(
    reader: &mut Reader<'_>,
    mut read: impl FnMut(&mut Reader<'_>) -> Result<Value, ProtocolError>,
) -> Result<Value, ProtocolError> {
    let count = usize::from(reader.read_u16()?);
    let mut values = Vec::with_capacity(count);
    for _ in 0..count {
        values.push(read(reader)?);
    }
    Ok(Value::Array(values))
}

fn read_map(
    reader: &mut Reader<'_>,
    mut read: impl FnMut(&mut Reader<'_>) -> Result<(String, Value), ProtocolError>,
) -> Result<Value, ProtocolError> {
    let count = usize::from(reader.read_u16()?);
    let mut values = Map::new();
    for _ in 0..count {
        let (key, value) = read(reader)?;
        values.insert(key, value);
    }
    Ok(Value::Object(values))
}

pub fn chat_message(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    match reader.read_u8()? {
        0 => {
            let channel = reader.read_string()?;
            let sender = reader.read_string()?;
            let id = reader.read_i32()?;
            let recipient = reader.read_string()?;
            let text = reader.read_string()?;
            Ok(json!({
                "channel": channel,
                "sender": sender,
                "id": id,
                "recipient": recipient,
                "text": text,
            }))
        }
        1 => {
            let text = reader.read_string()?;
            Ok(json!({"channel": "system", "text": text}))
        }
        tag => panic!("unknown chat tag {tag}"),
    }
}

pub fn ground_update(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    read_array(&mut reader, |reader| Ok(Value::from(reader.read_i64()?)))
}

pub fn equipment_update(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    let id = reader.read_i32()?;
    let username = reader.read_string()?;
    let slots = read_map(&mut reader, |reader| {
        let slot = reader.read_string()?;
        Ok((slot, read_item(reader)?))
    })?;
    let look = reader.read_i32()?;
    Ok(json!({
        "id": id,
        "username": username,
        "slots": slots,
        "look": look,
    }))
}

/// Species to tier and boss flag.
pub fn monster_tiers(
    payload: &[u8],
) -> Result<std::collections::HashMap<String, (u8, u8)>, ProtocolError> {
    let mut reader = Reader::new(payload);
    let mut rows = std::collections::HashMap::new();
    for _ in 0..reader.read_u16()? {
        let species = reader.read_string()?;
        rows.insert(species, (reader.read_u8()?, reader.read_u8()?));
    }
    assert!(reader.is_empty());
    Ok(rows)
}

pub fn npc_layout(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    let region = reader.read_string()?;
    let actors = read_array(&mut reader, |reader| {
        let id = reader.read_i32()?;
        let key = reader.read_string()?;
        let pos = [reader.read_i32()?, reader.read_i32()?, reader.read_i32()?];
        let yaw = reader.read_i64()?;
        let approach = [reader.read_i32()?, reader.read_i32()?, reader.read_i32()?];
        Ok(json!({
            "id": id,
            "key": key,
            "pos": pos,
            "yaw": yaw,
            "approach": approach,
        }))
    })?;
    Ok(json!({"region": region, "actors": actors}))
}

pub fn auction_listings(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    let flags = reader.read_u8()?;
    let rows = read_array(&mut reader, |reader| {
        let id = reader.read_i64()?;
        let key = reader.read_string()?;
        let tier = reader.read_i32()?;
        let count = reader.read_i32()?;
        let price = reader.read_i64()?;
        let row_flags = reader.read_u8()?;
        let mut row = Map::new();
        row.insert("id".to_string(), Value::from(id));
        row.insert("key".to_string(), Value::from(key));
        row.insert("tier".to_string(), Value::from(tier));
        row.insert("count".to_string(), Value::from(count));
        row.insert("price".to_string(), Value::from(price));
        row.insert("sell".to_string(), Value::from(row_flags & 1 != 0));
        row.insert("mine".to_string(), Value::from(row_flags & 2 != 0));
        if row_flags & 4 != 0 {
            row.insert("craftedBy".to_string(), Value::from(reader.read_string()?));
        }
        Ok(Value::Object(row))
    })?;
    Ok(json!({
        "reset": flags & 1 != 0,
        "last": flags & 2 != 0,
        "traded": flags & 4 != 0,
        "rows": rows,
    }))
}

pub fn auction_history(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    let key = reader.read_string()?;
    let tier = reader.read_i32()?;
    let days = reader.read_i64()?;
    let start = reader.read_i64()?;
    let step = reader.read_i64()?;
    let points = read_array(&mut reader, |reader| {
        Ok(json!({
            "index": reader.read_i64()?,
            "units": reader.read_i64()?,
            "gold": reader.read_i64()?,
        }))
    })?;
    Ok(json!({
        "key": key,
        "tier": tier,
        "days": days,
        "start": start,
        "step": step,
        "points": points,
    }))
}

pub fn inventory_update(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    match reader.read_u8()? {
        0 => {
            let mut state = read_bag(&mut reader)?;
            let message = reader.read_string()?;
            if reader.read_u8()? != 0 {
                let quotes = read_map(&mut reader, |reader| {
                    let key = reader.read_string()?;
                    Ok((key, Value::from(reader.read_i64()?)))
                })?;
                state
                    .as_object_mut()
                    .unwrap()
                    .insert("marketQuotes".to_string(), quotes);
            }
            Ok(json!({"state": state, "message": message}))
        }
        1 => {
            let state = read_bag(&mut reader)?;
            let left = reader.read_i32()?;
            let paid = reader.read_i64()?;
            Ok(json!({
                "state": state,
                "message": "",
                "receipt": {"left": left, "paid": paid},
            }))
        }
        tag => panic!("unknown inventory tag {tag}"),
    }
}

fn read_bag(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let rev = reader.read_i64()?;
    let serial = reader.read_i64()?;
    let gold = reader.read_i64()?;
    let bank_gold = reader.read_i64()?;
    let milled_at = reader.read_i64()?;
    let flags = reader.read_u8()?;
    let mut bag = Map::new();
    bag.insert("rev".to_string(), Value::from(rev));
    bag.insert("serial".to_string(), Value::from(serial));
    bag.insert("gold".to_string(), Value::from(gold));
    bag.insert("bank_gold".to_string(), Value::from(bank_gold));
    bag.insert("milledAt".to_string(), Value::from(milled_at));
    if flags & 1 != 0 {
        bag.insert("millYield".to_string(), read_yield(reader)?);
    }
    if flags & 2 != 0 {
        bag.insert("metalYield".to_string(), read_yield(reader)?);
    }
    if flags & 4 != 0 {
        bag.insert("essenceYield".to_string(), read_yield(reader)?);
    }
    bag.insert(
        "slots".to_string(),
        read_map(reader, |reader| {
            let slot = reader.read_string()?;
            Ok((slot, read_item(reader)?))
        })?,
    );
    bag.insert(
        "vault".to_string(),
        read_map(reader, |reader| {
            let slot = reader.read_string()?;
            Ok((slot, read_item(reader)?))
        })?,
    );
    bag.insert(
        "drops".to_string(),
        read_map(reader, |reader| {
            let id = reader.read_i64()?;
            Ok((id.to_string(), read_drop(reader)?))
        })?,
    );
    Ok(Value::Object(bag))
}

fn read_yield(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    read_array(reader, |reader| Ok(Value::from(reader.read_i32()?)))
}

fn read_drop(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let mut drop = Map::new();
    if reader.read_u8()? != 0 {
        drop.insert("item".to_string(), read_item(reader)?);
    }
    drop.insert("region".to_string(), Value::from(reader.read_string()?));
    drop.insert("point".to_string(), read_point(reader)?);
    drop.insert("anchor".to_string(), read_point(reader)?);
    drop.insert("expires".to_string(), Value::from(reader.read_i64()?));
    drop.insert("gold".to_string(), Value::from(reader.read_i32()?));
    Ok(Value::Object(drop))
}

fn read_point(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let x = reader.read_i32()?;
    let height = reader.read_i32()?;
    let y = reader.read_i32()?;
    Ok(json!({"horizontal": {"x": x, "y": y}, "height": height}))
}

fn read_item(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let uid = reader.read_i64()?;
    let key = reader.read_string()?;
    let tier = reader.read_i32()?;
    let count = reader.read_i32()?;
    let definition = reader.read_i32()?;
    let flags = reader.read_u8()?;
    let mut item = Map::new();
    item.insert("uid".to_string(), Value::from(uid));
    item.insert("key".to_string(), Value::from(key));
    item.insert("tier".to_string(), Value::from(tier));
    item.insert("count".to_string(), Value::from(count));
    item.insert("definition".to_string(), Value::from(definition));
    if flags & 1 != 0 {
        item.insert("instanceId".to_string(), Value::from(reader.read_string()?));
    }
    if flags & 2 != 0 {
        item.insert("craftedBy".to_string(), Value::from(reader.read_string()?));
    }
    Ok(Value::Object(item))
}

pub fn social_update(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    match reader.read_u8()? {
        0 => {
            let members = read_array(&mut reader, |reader| Ok(Value::from(reader.read_string()?)))?;
            Ok(json!({"type": "party", "members": members}))
        }
        1 => {
            let id = reader.read_i32()?;
            let name = reader.read_string()?;
            let version = reader.read_i64()?;
            let mine = read_offer(&mut reader)?;
            let theirs = read_offer(&mut reader)?;
            let ready = reader.read_u8()? != 0;
            let peer_ready = reader.read_u8()? != 0;
            Ok(json!({
                "type": "trade",
                "id": id,
                "name": name,
                "version": version,
                "mine": mine,
                "theirs": theirs,
                "ready": ready,
                "peerReady": peer_ready,
            }))
        }
        2 => {
            let message = reader.read_string()?;
            Ok(json!({"type": "closed", "message": message}))
        }
        3 => {
            let id = reader.read_i32()?;
            let name = reader.read_string()?;
            Ok(json!({"type": "invite", "id": id, "name": name}))
        }
        5 => {
            let id = reader.read_i32()?;
            let name = reader.read_string()?;
            Ok(json!({"type": "trade_ask", "id": id, "name": name}))
        }
        6 => Ok(json!({"type": "account", "gm": reader.read_u8()? != 0})),
        4 => {
            let mut inspect = Map::new();
            inspect.insert("type".to_string(), Value::from("inspect"));
            if reader.read_u8()? != 0 {
                inspect.insert("player".to_string(), Value::from(reader.read_i32()?));
            }
            inspect.insert("name".to_string(), Value::from(reader.read_string()?));
            let stats = read_map(&mut reader, |reader| {
                let stat = reader.read_string()?;
                Ok((stat, Value::from(reader.read_i64()?)))
            })?;
            inspect.insert("stats".to_string(), stats);
            let gear = read_map(&mut reader, |reader| {
                let slot = reader.read_string()?;
                Ok((slot, read_item(reader)?))
            })?;
            inspect.insert("gear".to_string(), gear);
            Ok(Value::Object(inspect))
        }
        tag => panic!("unknown social tag {tag}"),
    }
}

fn read_offer(reader: &mut Reader<'_>) -> Result<Value, ProtocolError> {
    let mut offer = Map::new();
    offer.insert("frozen".into(), Value::from(reader.read_u8()? != 0));
    offer.insert("edited".into(), Value::from(reader.read_i64()?));
    let mut items = Vec::new();
    for _ in 0..reader.read_u8()? {
        items.push(json!({"slot":reader.read_string()?, "item":read_item(reader)?}));
    }
    offer.insert("items".into(), Value::Array(items));
    offer.insert("gold".to_string(), Value::from(reader.read_i64()?));
    offer.insert("revision".to_string(), Value::from(reader.read_i64()?));
    Ok(Value::Object(offer))
}

pub fn arena_update(payload: &[u8]) -> Result<Value, ProtocolError> {
    let mut reader = Reader::new(payload);
    match reader.read_u8()? {
        0 => {
            let id = reader.read_i32()?;
            let name = reader.read_string()?;
            let until = reader.read_u64()?;
            Ok(json!({"type": "invite", "id": id, "name": name, "until": until}))
        }
        1 => {
            let players = read_array(&mut reader, |reader| {
                let id = reader.read_i32()?;
                let name = reader.read_string()?;
                Ok(json!({"id": id, "name": name}))
            })?;
            let matches = read_array(&mut reader, |reader| {
                let id = reader.read_i64()?;
                let title = reader.read_string()?;
                Ok(json!({"id": id, "title": title}))
            })?;
            let ranking = read_array(&mut reader, |reader| {
                let name = reader.read_string()?;
                let rating = reader.read_i64()?;
                let wins = reader.read_i64()?;
                let losses = reader.read_i64()?;
                let draws = reader.read_i64()?;
                Ok(json!({
                    "name": name,
                    "rating": rating,
                    "wins": wins,
                    "losses": losses,
                    "draws": draws,
                }))
            })?;
            Ok(json!({
                "type": "list",
                "players": players,
                "matches": matches,
                "ranking": ranking,
            }))
        }
        2 => {
            let id = reader.read_i32()?;
            Ok(json!({"type": "expired", "id": id}))
        }
        3 => {
            let text = reader.read_string()?;
            Ok(json!({"type": "return", "text": text}))
        }
        tag @ (4 | 11) => {
            let title = reader.read_string()?;
            let start = reader.read_u64()?;
            let end = reader.read_u64()?;
            let watch = reader.read_u8()? != 0;
            let a = reader.read_i32()?;
            let b = reader.read_i32()?;
            let mut teams = Vec::new();
            for _ in 0..if tag == 11 { 2 } else { 0 } {
                teams.push(read_array(&mut reader, |reader| {
                    Ok(json!([reader.read_i32()?, reader.read_string()?]))
                })?);
            }
            Ok(json!({
                "teams": teams,
                "type": "enter",
                "title": title,
                "start": start,
                "end": end,
                "watch": watch,
                "a": a,
                "b": b,
            }))
        }
        5 => {
            let text = reader.read_string()?;
            Ok(json!({"type": "notice", "text": text}))
        }
        6 => {
            let run_id = reader.read_u64()?;
            let result = reader.read_u8()?;
            let survival_ms = reader.read_i32()? as u32;
            let kills = reader.read_i32()? as u32;
            let damage = reader.read_u64()?;
            Ok(json!({
                "type": "survival_result",
                "run_id": run_id,
                "result": result,
                "survival_ms": survival_ms,
                "kills": kills,
                "damage": damage,
            }))
        }
        7 => Ok(json!({
            "type": "survival_stats",
            "run_id": reader.read_u64()?,
            "result": reader.read_u8()?,
            "survival_ms": reader.read_i32()?,
            "kills": reader.read_i32()?,
            "damage": reader.read_u64()?,
            "highest_hit": reader.read_i32()?,
            "damage_taken": reader.read_u64()?,
            "place": reader.read_u8()?,
        })),
        8 => {
            let mut rows = Vec::new();
            for _ in 0..reader.read_u16()? {
                let name = reader.read_string()?;
                let damage = reader.read_i64()?;
                let survival_ms = reader.read_i32()?;
                let kills = reader.read_i32()?;
                let mut gear = Vec::new();
                for _ in 0..reader.read_u16()? {
                    gear.push(json!([
                        reader.read_string()?,
                        reader.read_string()?,
                        reader.read_u8()?
                    ]));
                }
                rows.push(json!({
                    "name": name, "damage": damage, "survival_ms": survival_ms,
                    "kills": kills, "gear": gear,
                }));
            }
            Ok(json!({"type": "survival_ranking", "rows": rows}))
        }
        9 => Ok(json!({
            "type": "queue",
            "queued": reader.read_u8()? == 1,
            "waiting": reader.read_u16()?,
        })),
        10 => Ok(json!({
            "type": "team_queue",
            "size": reader.read_u8()?,
            "party": reader.read_u8()? == 1,
            "waiting": [reader.read_u16()?, reader.read_u16()?, reader.read_u16()?],
        })),
        12 => {
            let size = reader.read_u8()?;
            let rows = read_array(&mut reader, |reader| {
                Ok(json!([
                    reader.read_string()?,
                    reader.read_i64()?,
                    reader.read_i64()?,
                    reader.read_i64()?,
                    reader.read_i64()?
                ]))
            })?;
            Ok(json!({"type": "ranking", "size": size, "rows": rows}))
        }
        tag => panic!("unknown arena tag {tag}"),
    }
}
