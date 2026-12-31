//! Dashboard read routes. They mirror the GET cases in Java
//! `LocalAdminServer.api` and read shared state without blocking the loop.

use std::collections::HashMap;
use std::time::Duration;

use axum::body::Bytes;
use axum::extract::{Query, State};
use axum::http::{HeaderMap, Method, StatusCode};
use axum::response::Response;
use serde_json::{Map, Value, json};

use super::{AdminState, json_response, method_not_allowed};
use crate::content::items::{GEAR_STATS, ItemRules};
use crate::events::admin::{AdminEvent, AdminFailure, AdminReply};
use crate::events::inventory::AdminReply as InventoryAdminReply;
use crate::events::{Event, InventoryEvent};
use crate::game::models::inventory::{market_type, market_types};
use crate::storage::elastic::{Rule, Tuning};
use crate::storage::market::{MarketType, Pricing, TuningChange};

/// Rankings for the public website. This is the only route meant to be
/// published through a reverse proxy, so it carries character names, gold
/// totals, and arena results and nothing else about an account. The reply is
/// shared for a few seconds because every open page polls it.
pub(super) async fn leaderboard(State(state): State<AdminState>, method: Method) -> Response {
    const FRESH_MS: i64 = 5_000;
    if method != Method::GET {
        return method_not_allowed();
    }
    let mut cached = state.leaderboard.lock().await;
    let now = crate::clock::now_ms();
    let body = match cached.as_ref() {
        Some((at, body)) if (0..FRESH_MS).contains(&(now - at)) => body.clone(),
        _ => {
            super::demand_live(&state).await;
            let rankings = state
                .store
                .gold_ranking()
                .and_then(|gold| Ok((gold, state.store.arena_ranking()?)));
            let (gold, arena) = match rankings {
                Ok(rankings) => rankings,
                Err(error) => {
                    eprintln!("[admin] leaderboard: {error:#}");
                    return dashboard_failed();
                }
            };
            let body = json!({
                "online": state.live.players().len(),
                "gold": gold,
                "arena": arena,
                "updated_at": now,
            });
            *cached = Some((now, body.clone()));
            body
        }
    };
    drop(cached);
    let mut response = json_response(StatusCode::OK, body);
    response.headers_mut().insert(
        axum::http::header::ACCESS_CONTROL_ALLOW_ORIGIN,
        axum::http::HeaderValue::from_static("*"),
    );
    response
}

pub(super) async fn players(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    super::demand_live(&state).await;
    json_response(StatusCode::OK, Value::Array(state.live.players()))
}

pub(super) async fn accounts(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    super::demand_live(&state).await;
    let rows = match state.store.dashboard_characters() {
        Ok(rows) => rows,
        Err(error) => {
            eprintln!("[admin] listing accounts: {error}");
            return dashboard_failed();
        }
    };
    let live = state.live.players();
    let by_id: HashMap<i64, &Value> = live
        .iter()
        .filter_map(|row| Some((row.get("character_id")?.as_i64()?, row)))
        .collect();
    let bots = super::bots::activity(&state);
    let rows: Vec<Value> = rows
        .into_iter()
        .map(|mut row| {
            let id = row.get("character_id").and_then(Value::as_i64).unwrap_or(0);
            let online = by_id.contains_key(&id);
            if let Some(object) = row.as_object_mut() {
                object.insert("online".to_string(), json!(online));
                let plan = object
                    .get("username")
                    .and_then(Value::as_str)
                    .and_then(|name| bots.get(name))
                    .filter(|_| online);
                if let Some(plan) = plan {
                    object.insert("plan".to_string(), json!(plan));
                }
                if let Some(live) = by_id.get(&id) {
                    for key in ["region", "x", "z", "height", "gold", "bank_gold", "doing"] {
                        if let Some(value) = live.get(key) {
                            object.insert(key.to_string(), value.clone());
                        }
                    }
                }
            }
            row
        })
        .collect();
    json_response(StatusCode::OK, Value::Array(rows))
}

pub(super) async fn character(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let id = query_i32(&params, "id", -1);
    super::demand_character(&state, id).await;
    let stored = match state.store.dashboard_character(id) {
        Ok(value) => value,
        Err(error) => {
            eprintln!("[admin] reading character {id}: {error}");
            return dashboard_failed();
        }
    };
    if stored.is_null() {
        return json_response(StatusCode::OK, json!({"character": {}}));
    }
    let live = state.live.character(id);
    let mut row = stored.as_object().cloned().unwrap_or_default();
    let mut root = row
        .get("inventory")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default();
    if let Some(live) = &live {
        // Right after a change the saved bag is a moment ahead of the live one.
        let rev = |bag: &Map<String, Value>| bag.get("rev").and_then(Value::as_i64);
        if let Some(inventory) = live.get("inventory").and_then(Value::as_object)
            && rev(inventory) >= rev(&root)
        {
            root = inventory.clone();
        }
        row.insert("online".to_string(), json!(true));
        if let Some(region) = live.get("region") {
            row.insert("region".to_string(), region.clone());
        }
        row.insert(
            "position".to_string(),
            json!({
                "x": live.get("x").cloned().unwrap_or(Value::Null),
                "z": live.get("z").cloned().unwrap_or(Value::Null),
                "height": live.get("height").cloned().unwrap_or(Value::Null),
            }),
        );
        if let Some(doing) = live.get("doing") {
            row.insert("doing".to_string(), doing.clone());
        }
        if let Some(hp) = live.get("hp") {
            row.insert("hp".to_string(), hp.clone());
        }
        if let Some(max_hp) = live.get("max_hp") {
            row.insert("max_hp".to_string(), max_hp.clone());
        }
        if let Some(stats) = live.get("stats") {
            row.insert("stats".to_string(), stats.clone());
        }
    } else {
        row.insert("online".to_string(), json!(false));
    }
    for value in root.values_mut() {
        *value = gson_map_value(value);
    }
    let slots = root.get("slots").cloned().unwrap_or_else(|| json!({}));
    if live.is_some() || !row.contains_key("equipment") {
        row.insert(
            "equipment".to_string(),
            Value::Array(equipment_rows(&state, &slots)),
        );
    }
    if !row.contains_key("stats") {
        row.insert(
            "stats".to_string(),
            Value::Object(character_stats(&state, &slots)),
        );
    }
    row.insert(
        "gold".to_string(),
        root.get("gold").cloned().unwrap_or_else(|| json!(0)),
    );
    row.insert(
        "bank_gold".to_string(),
        root.get("bank_gold").cloned().unwrap_or_else(|| json!(0)),
    );
    row.insert("slots".to_string(), slots);
    row.insert(
        "vault".to_string(),
        root.get("vault").cloned().unwrap_or_else(|| json!({})),
    );
    match state.store.open_orders(id) {
        Ok(orders) => {
            row.insert("orders".to_string(), json!(orders));
        }
        Err(error) => {
            eprintln!("[admin] reading orders of character {id}: {error}");
            return dashboard_failed();
        }
    }
    match state.store.quests(id) {
        Ok(quests) => {
            row.insert("quests".to_string(), json!(quests));
        }
        Err(error) => {
            eprintln!("[admin] reading quests for character {id}: {error}");
            return dashboard_failed();
        }
    }
    json_response(StatusCode::OK, json!({"character": Value::Object(row)}))
}

pub(super) async fn items(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let mut rows = Vec::new();
    for (key, item) in state.catalogs.items.equipment_snapshot() {
        for (tier, grade) in item.tiers {
            let Ok(tier) = tier.parse::<i64>() else {
                continue;
            };
            rows.push(json!({
                "key": key,
                "slot": item.slot,
                "icon": item.icon,
                "tier": tier,
                "id": grade.id,
                "name": grade.name,
                "stats": Value::Object(grade.stats),
                "attack": grade.attack,
                "skill": grade.skill,
                "passives": grade.passives,
                "editable": !key.starts_with("relic_"),
            }));
        }
    }
    let catalog = &state.catalogs.items;
    let grades = |key: &str| {
        if catalog.is_special(key) {
            1..=5
        } else {
            1..=1
        }
    };
    let materials = catalog.materials().iter();
    for ((key, id), tier) in materials.flat_map(|row| grades(row.0).map(move |tier| (row, tier))) {
        rows.push(json!({
            "key": key,
            "slot": "material",
            "tier": tier,
            "id": id,
            "name": label_snake(key),
            "stats": {},
            "editable": false,
        }));
    }
    for tier in 1..=6 {
        rows.push(json!({
            "key": "cape",
            "slot": "back",
            "tier": tier,
            "id": -200 - tier,
            "name": format!("Cape T{tier}"),
            "stats": {},
            "editable": false,
        }));
    }
    json_response(StatusCode::OK, Value::Array(rows))
}

pub(super) async fn gold_ledger(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    dashboard_log(&state, &params, "gold_ledger", method)
}

pub(super) async fn action_log(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    dashboard_log(&state, &params, "character_action_log", method)
}

fn dashboard_log(
    state: &AdminState,
    params: &HashMap<String, String>,
    table: &str,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let character_id = query_i32(params, "characterId", 0);
    match state.store.dashboard_log(table, character_id, 100) {
        Ok(rows) => json_response(StatusCode::OK, Value::Array(rows)),
        Err(error) => {
            eprintln!("[admin] reading {table}: {error}");
            dashboard_failed()
        }
    }
}

pub(super) async fn chat(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let channel = params.get("channel").map(String::as_str).unwrap_or("");
    let user = params.get("user").map(String::as_str).unwrap_or("");
    let before = query_i32(&params, "before", 0);
    match state.store.chat_history(channel, user, before) {
        Ok(rows) => json_response(StatusCode::OK, json!(rows)),
        Err(error) => {
            eprintln!("[admin] reading chat: {error}");
            dashboard_failed()
        }
    }
}

pub(super) async fn market(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let recipes = match market_types(&state.catalogs.items) {
        Ok(recipes) => recipes,
        Err(error) => {
            eprintln!("[admin] listing market recipes: {error}");
            return dashboard_failed();
        }
    };
    let all = params.get("scope").map(String::as_str) == Some("all");
    let search = params.get("search").map(String::as_str).unwrap_or("");
    let offset = query_i32(&params, "offset", 0);
    let items = state.catalogs.items.clone();
    let resolve = move |key: &str, tier: i64| {
        market_type(&items, key, tier as i32).unwrap_or_else(|_| MarketType {
            key: key.to_string(),
            tier,
            group: String::new(),
        })
    };
    match state
        .market
        .dashboard(&recipes, resolve, all, search, offset)
    {
        Ok(dashboard) => json_response(
            StatusCode::OK,
            serde_json::to_value(dashboard).unwrap_or_else(|_| json!({})),
        ),
        Err(error) => market_error(error),
    }
}

pub(super) async fn market_trends(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let key = params.get("key").map(String::as_str).unwrap_or("");
    let tier = query_i32(&params, "tier", 0);
    let hours = query_i32(&params, "hours", 24);
    match state.market.trends(key, tier, hours) {
        Ok(trends) => json_response(
            StatusCode::OK,
            serde_json::to_value(trends).unwrap_or_else(|_| json!({})),
        ),
        Err(error) => market_error(error),
    }
}

pub(super) async fn market_history(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let id = params.get("id").map(String::as_str).unwrap_or("");
    let id = match java_uuid(id) {
        Ok(id) => id,
        Err(message) => return bad_request(&message),
    };
    match state.market.history(&id) {
        Ok(Some(history)) => json_response(
            StatusCode::OK,
            serde_json::to_value(history).unwrap_or_else(|_| json!({})),
        ),
        Ok(None) => json_response(
            StatusCode::NOT_FOUND,
            json!({"error": "No tracked item with that UUID."}),
        ),
        Err(error) => {
            eprintln!("[admin] reading market history: {error}");
            dashboard_failed()
        }
    }
}

pub(super) async fn quests(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let active = match state.store.active_quest_counts() {
        Ok(active) => active,
        Err(error) => {
            eprintln!("[admin] counting active quests: {error}");
            return dashboard_failed();
        }
    };
    super::demand_live(&state).await;
    let npcs = state.live.npcs();
    let npc_labels: HashMap<String, String> = npcs
        .iter()
        .filter_map(|row| {
            let region = row.get("region")?.as_str()?;
            let id = row.get("id")?.as_i64()?;
            let label = row.get("label")?.as_str()?;
            Some((format!("{region}:{id}"), label.to_string()))
        })
        .collect();
    let mut items: Vec<Value> = state
        .catalogs
        .items
        .quest_item_keys()
        .into_iter()
        .map(|key| {
            let label = state
                .catalogs
                .items
                .gear_item(&key)
                .and_then(|item| item.tiers.get("1").map(|tier| tier.name.clone()))
                .unwrap_or_else(|| label_snake(&key));
            json!({"key": key, "label": label})
        })
        .collect();
    items.sort_by_key(|row| row["label"].as_str().unwrap_or("").to_string());
    let mut monsters: Vec<Value> = state
        .catalogs
        .monsters
        .models()
        .iter()
        .map(|(key, model)| json!({"key": key, "label": model.name}))
        .collect();
    monsters.sort_by_key(|row| row["label"].as_str().unwrap_or("").to_string());
    let mut voices = Vec::new();
    for entry in state.catalogs.quests.voice_entries() {
        let mut row = serde_json::to_value(entry).unwrap_or_else(|_| json!({}));
        if let Some(object) = row.as_object_mut() {
            let label = object
                .get("speaker")
                .and_then(Value::as_object)
                .and_then(|speaker| {
                    let region = speaker.get("region")?.as_str()?;
                    let id = speaker.get("npc")?.as_i64()?;
                    Some(
                        npc_labels
                            .get(&format!("{region}:{id}"))
                            .cloned()
                            .unwrap_or_else(|| format!("{region} \u{00b7} NPC {id}")),
                    )
                });
            if let Some(label) = label {
                object.insert("speaker_label".to_string(), json!(label));
            }
        }
        voices.push(row);
    }
    json_response(
        StatusCode::OK,
        json!({
            "revision": state.catalogs.quests.revision(),
            "quests": state.catalogs.quests.raw_quests(),
            "active": active,
            "npcs": npcs,
            "items": items,
            "monsters": monsters,
            "resources": [
                {"key": "wood", "label": "Wood"},
                {"key": "ore", "label": "Ore"},
            ],
            "voice": voices,
        }),
    )
}

pub(super) async fn quest_voice(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let quest = params.get("quest").map(String::as_str).unwrap_or("");
    let slot = params.get("slot").map(String::as_str).unwrap_or("");
    let Some(path) = state.catalogs.quests.voice_file(quest, slot) else {
        return json_response(
            StatusCode::NOT_FOUND,
            json!({"error": "voice recording not found"}),
        );
    };
    let bytes = match tokio::fs::read(&path).await {
        Ok(bytes) => bytes,
        Err(_) => {
            return json_response(
                StatusCode::NOT_FOUND,
                json!({"error": "voice recording not found"}),
            );
        }
    };
    let mut response = Response::new(axum::body::Body::from(bytes));
    let headers = response.headers_mut();
    headers.insert(
        axum::http::header::CONTENT_TYPE,
        axum::http::HeaderValue::from_static("audio/ogg"),
    );
    headers.insert(
        axum::http::header::CACHE_CONTROL,
        axum::http::HeaderValue::from_static("no-store"),
    );
    headers.insert(
        "X-Content-Type-Options",
        axum::http::HeaderValue::from_static("nosniff"),
    );
    response
}

pub(crate) fn dashboard_failed() -> Response {
    json_response(
        StatusCode::INTERNAL_SERVER_ERROR,
        json!({"error": "dashboard request failed"}),
    )
}

pub(crate) fn bad_request(message: &str) -> Response {
    json_response(
        StatusCode::BAD_REQUEST,
        json!({"error": safe_message(message)}),
    )
}

fn equipment_rows(state: &AdminState, slots: &Value) -> Vec<Value> {
    let Some(slots) = slots.as_object() else {
        return Vec::new();
    };
    let mut rows = Vec::new();
    for (slot, item) in slots {
        if slot.bytes().all(|byte| byte.is_ascii_digit()) {
            continue;
        }
        let Some(item) = item.as_object() else {
            continue;
        };
        let key = item.get("key").and_then(Value::as_str).unwrap_or("");
        let tier_value = item.get("tier").cloned().unwrap_or(Value::Null);
        let tier = number_int(&tier_value).unwrap_or(1) as i32;
        let name = state
            .catalogs
            .items
            .gear_tier(key, tier)
            .map(|tier| tier.name)
            .unwrap_or_else(|| key.to_string());
        rows.push(json!({
            "slot": slot,
            "key": key,
            "tier": tier_value,
            "count": item.get("count").cloned().unwrap_or(Value::Null),
            "name": name,
        }));
    }
    rows
}

fn character_stats(state: &AdminState, slots: &Value) -> serde_json::Map<String, Value> {
    let mut stats: std::collections::BTreeMap<String, i64> = std::collections::BTreeMap::new();
    stats.insert("attack_power".to_string(), 10);
    stats.insert("skill_power".to_string(), 10);
    stats.insert("defense".to_string(), 10);
    stats.insert("max_hp".to_string(), 500);
    stats.insert("base_regen".to_string(), 1);
    let Some(slots) = slots.as_object() else {
        return stats
            .into_iter()
            .map(|(key, value)| (key, json!(value)))
            .collect();
    };
    for (slot, item) in slots {
        if slot.bytes().all(|byte| byte.is_ascii_digit()) {
            continue;
        }
        let Some(item) = item.as_object() else {
            continue;
        };
        let key = item.get("key").and_then(Value::as_str).unwrap_or("");
        let tier = item.get("tier").and_then(number_int).unwrap_or(1) as i32;
        let Some(gear) = state.catalogs.items.gear_tier(key, tier) else {
            continue;
        };
        for (stat, value) in &gear.stats {
            if let Some(value) = value.as_i64() {
                *stats.entry(stat.clone()).or_insert(0) += value;
            }
        }
    }
    stats
        .into_iter()
        .map(|(key, value)| (key, json!(value)))
        .collect()
}

fn number_int(value: &Value) -> Option<i64> {
    let number = value.as_number()?;
    number.as_i64().or_else(|| {
        let float = number.as_f64()?;
        (float.is_finite() && float.fract() == 0.0).then_some(float as i64)
    })
}

/// Java converts JSON parsed into a `Map` to `Double` values. `/api/character`
/// does that for the inventory root, then copies `gold`, `bank_gold`, `slots`
/// and `vault` back onto the row.
fn gson_map_value(value: &Value) -> Value {
    match value {
        Value::Number(number) => number
            .as_f64()
            .and_then(serde_json::Number::from_f64)
            .map(Value::Number)
            .unwrap_or(Value::Null),
        Value::Array(values) => Value::Array(values.iter().map(gson_map_value).collect()),
        Value::Object(values) => Value::Object(
            values
                .iter()
                .map(|(key, value)| (key.clone(), gson_map_value(value)))
                .collect(),
        ),
        _ => value.clone(),
    }
}

fn label_snake(key: &str) -> String {
    key.split('_')
        .map(|word| {
            let mut chars = word.chars();
            match chars.next() {
                Some(first) => first.to_uppercase().collect::<String>() + chars.as_str(),
                None => String::new(),
            }
        })
        .collect::<Vec<_>>()
        .join(" ")
}

fn query_i32(params: &HashMap<String, String>, key: &str, fallback: i64) -> i64 {
    params
        .get(key)
        .and_then(|value| value.parse::<i32>().ok())
        .map(i64::from)
        .unwrap_or(fallback)
}

fn market_error(error: anyhow::Error) -> Response {
    let message = error.to_string();
    if matches!(
        message.as_str(),
        "Invalid market filter"
            | "Invalid time range"
            | "Unknown equipment group or tier."
            | "No recorded history for this item."
    ) {
        bad_request(&message)
    } else {
        eprintln!("[admin] market request failed: {error}");
        dashboard_failed()
    }
}

/// Match `java.util.UUID.fromString` and its `toString` normalization. Java
/// accepts short groups, pads them with leading zeros, and rejects strings
/// longer than 36 UTF-16 units before parsing.
fn java_uuid(value: &str) -> Result<String, String> {
    if value.encode_utf16().count() > 36 {
        return Err("UUID string too large".to_string());
    }
    let dashes: Vec<usize> = value
        .char_indices()
        .filter_map(|(index, character)| (character == '-').then_some(index))
        .collect();
    if dashes.len() != 4 {
        return Err(format!("Invalid UUID string: {value}"));
    }
    let parts = [
        &value[..dashes[0]],
        &value[dashes[0] + 1..dashes[1]],
        &value[dashes[1] + 1..dashes[2]],
        &value[dashes[2] + 1..dashes[3]],
        &value[dashes[3] + 1..],
    ];
    let most = ((parse_java_hex(parts[0])? & 0xffff_ffff) << 32)
        | ((parse_java_hex(parts[1])? & 0xffff) << 16)
        | (parse_java_hex(parts[2])? & 0xffff);
    let least = ((parse_java_hex(parts[3])? & 0xffff) << 48)
        | (parse_java_hex(parts[4])? & 0xffff_ffff_ffff);
    Ok(format!(
        "{:08x}-{:04x}-{:04x}-{:04x}-{:012x}",
        most >> 32,
        (most >> 16) & 0xffff,
        most & 0xffff,
        least >> 48,
        least & 0xffff_ffff_ffff
    ))
}

fn parse_java_hex(segment: &str) -> Result<u64, String> {
    if segment.is_empty() {
        return Err("For input string: \"\" under radix 16".to_string());
    }
    let mut significant = 0;
    let mut value = 0_u128;
    for (index, character) in segment.char_indices() {
        if index == 0 && character == '+' {
            continue;
        }
        let Some(digit) = character.to_digit(16) else {
            return Err(format!("Error at index {index} in: \"{segment}\""));
        };
        if significant > 0 || digit != 0 {
            significant += 1;
        }
        if significant > 16 {
            return Err(format!("Error at index {index} in: \"{segment}\""));
        }
        value = (value << 4) | u128::from(digit);
    }
    if segment == "+" {
        return Err("For input string: \"+\" under radix 16".to_string());
    }
    Ok(value as u64)
}

pub(super) async fn create_account(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let username = match string_field(&body, "username") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let password = match string_field(&body, "password") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let character_name = match string_field(&body, "characterName") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let character_name = (!character_name.is_empty()).then_some(character_name);
    await_admin(&state, |reply| AdminEvent::CreateAccount {
        username,
        password,
        character_name,
        reply,
    })
    .await
}

pub(super) async fn set_role(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let account = match long_field(&body, "accountId") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let role = match string_field(&body, "role") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    await_admin(&state, |reply| AdminEvent::SetRole {
        account,
        role,
        reply,
    })
    .await
}

pub(super) async fn give_item(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let id = match integer_field(&body, "characterId", -1) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let key = match string_field(&body, "key") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let tier = match integer_field(&body, "tier", -1) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let count = match integer_field(&body, "count", -1) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    match await_inventory(&state, |reply| InventoryEvent::AdminGive {
        id: i64::from(id),
        key,
        tier,
        count,
        reply: Some(reply),
    })
    .await
    {
        Ok(()) => json_response(
            StatusCode::OK,
            json!({"ok": true, "message": "Item granted."}),
        ),
        Err(response) => response,
    }
}

pub(super) async fn give_gold(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let id = match integer_field(&body, "characterId", -1) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let amount = match long_field(&body, "amount") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    match await_inventory(&state, |reply| InventoryEvent::AdminAdjustGold {
        id: i64::from(id),
        amount,
        reply: Some(reply),
    })
    .await
    {
        Ok(()) => json_response(
            StatusCode::OK,
            json!({"ok": true, "message": "Gold updated."}),
        ),
        Err(response) => response,
    }
}

/// GET lists what an item can have. POST `{key, tier, item}` replaces one tier.
pub(super) async fn edit_item(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method == Method::GET {
        return json_response(StatusCode::OK, json!({"stats": GEAR_STATS}));
    }
    if method != Method::POST {
        return method_not_allowed();
    }
    let mut body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let key = match string_field(&body, "key") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let tier = match integer_field(&body, "tier", -1) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let item = body.remove("item").unwrap_or_default();
    let draft = match serde_json::from_value(item) {
        Ok(draft) => draft,
        Err(error) => return bad_request(&format!("The item is not valid: {error}.")),
    };
    await_admin(&state, |reply| AdminEvent::EditGear {
        key,
        tier,
        draft,
        reply,
    })
    .await
}

/// GET lists the items with rules. POST `{key, no_destroy, no_trade, no_sell}`
/// sets them for one item.
pub(super) async fn item_rules(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method == Method::GET {
        return json_response(StatusCode::OK, json!(state.catalogs.items.all_rules()));
    }
    if method != Method::POST {
        return method_not_allowed();
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let key = match string_field(&body, "key") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let set = |name: &str| body.get(name).and_then(Value::as_bool);
    let (Some(no_destroy), Some(no_trade), Some(no_sell)) =
        (set("no_destroy"), set("no_trade"), set("no_sell"))
    else {
        return bad_request("Choose yes or no for every rule.");
    };
    let rules = ItemRules {
        no_destroy,
        no_trade,
        no_sell,
        contraband: set("contraband").unwrap_or(false),
    };
    await_admin(&state, |reply| AdminEvent::EditItemRules {
        key,
        rules,
        reply,
    })
    .await
}

/// GET lists every monster with its map, tier, gear and stats. POST previews
/// or saves one monster.
pub(super) async fn monster_gear(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method == Method::GET {
        return await_admin(&state, |reply| AdminEvent::MonsterGear { reply }).await;
    }
    if method != Method::POST {
        return method_not_allowed();
    }
    if let Err(response) = require_json(&headers) {
        return response;
    }
    let draft = match serde_json::from_slice(&body) {
        Ok(draft) => draft,
        Err(_) => return bad_request("Invalid monster settings. Use whole numbers for health."),
    };
    await_admin(&state, |reply| AdminEvent::SaveMonster { draft, reply }).await
}

/// GET lists what every monster and chest drops. POST saves one of them.
pub(super) async fn monster_drops(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method == Method::GET {
        return await_admin(&state, |reply| AdminEvent::MonsterDrops { reply }).await;
    }
    if method != Method::POST {
        return method_not_allowed();
    }
    if let Err(response) = require_json(&headers) {
        return response;
    }
    let draft = match serde_json::from_slice(&body) {
        Ok(draft) => draft,
        Err(_) => return bad_request("Invalid drops. Use whole numbers for gold and amounts."),
    };
    await_admin(&state, |reply| AdminEvent::SaveDrops { draft, reply }).await
}

/// GET lists the spawn polygons of all monsters. POST changes one of them.
pub(super) async fn spawns(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method == Method::GET {
        return await_admin(&state, |reply| AdminEvent::SpawnSummary { reply }).await;
    }
    if method != Method::POST {
        return method_not_allowed();
    }
    if let Err(response) = require_json(&headers) {
        return response;
    }
    let change = match serde_json::from_slice(&body) {
        Ok(change) => change,
        Err(_) => return bad_request("Use whole numbers for points and maximum."),
    };
    await_admin(&state, |reply| AdminEvent::SpawnChange { change, reply }).await
}

pub(super) async fn market_pricing(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    if let Err(response) = require_json(&headers) {
        return response;
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let group = match string_field(&body, "group") {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let pricing = match pricing_from(&body, group) {
        Ok(pricing) => pricing,
        Err(message) => return bad_request(&message),
    };
    await_admin(&state, |reply| AdminEvent::ConfigureMarket {
        pricing,
        reply,
    })
    .await
}

pub(super) async fn market_tuning(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    if let Err(response) = require_json(&headers) {
        return response;
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let change = match tuning_from(&body) {
        Ok(change) => change,
        Err(message) => return bad_request(&message),
    };
    await_admin(&state, |reply| AdminEvent::TuneMarket { change, reply }).await
}

pub(super) async fn quests_save(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    if let Err(response) = require_json(&headers) {
        return response;
    }
    let body = match request_body(&body) {
        Ok(body) => body,
        Err(response) => return response,
    };
    let Some(id_value) = body.get("id") else {
        return bad_request("Quest save needs id, revision and quest.");
    };
    let Some(quest) = body.get("quest").and_then(Value::as_object).cloned() else {
        return bad_request("Quest save needs id, revision and quest.");
    };
    let Some(revision_value) = body.get("revision") else {
        return bad_request("Quest save needs id, revision and quest.");
    };
    if id_value.is_null() {
        return bad_request("Quest save needs id, revision and quest.");
    }
    let id = match gson_string(id_value) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    let revision = match gson_int(revision_value) {
        Ok(value) => value,
        Err(error) => return field_failed(error),
    };
    await_admin(&state, |reply| AdminEvent::SaveQuest {
        id,
        quest: Some(quest),
        revision,
        reply,
    })
    .await
}

pub(crate) fn require_json(headers: &HeaderMap) -> Result<(), Response> {
    let content_type = headers
        .get(axum::http::header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .unwrap_or("");
    if !content_type.eq_ignore_ascii_case("application/json") {
        return Err(bad_request("Expected JSON."));
    }
    Ok(())
}

pub(super) fn request_body(body: &[u8]) -> Result<Map<String, Value>, Response> {
    if body.len() > 65_536 {
        return Err(bad_request("Request is too large."));
    }
    let value: Value = match serde_json::from_slice(body) {
        Ok(value) => value,
        Err(_) => return Err(bad_request("Invalid JSON request.")),
    };
    value
        .as_object()
        .cloned()
        .ok_or_else(|| bad_request("Invalid JSON request."))
}

enum GsonFieldError {
    BadRequest(String),
    Server,
}

/// Java `getAsString` coerces primitives and unwraps a one-element array.
fn gson_string(value: &Value) -> Result<String, GsonFieldError> {
    match value {
        Value::String(value) => Ok(value.clone()),
        Value::Number(value) => Ok(value.to_string()),
        Value::Bool(value) => Ok(value.to_string()),
        Value::Array(values) if values.len() == 1 => gson_string(&values[0]),
        _ => Err(GsonFieldError::Server),
    }
}

fn number_text(value: &serde_json::Number) -> String {
    value.to_string()
}

/// Java `LazilyParsedNumber` integer conversion: numbers are truncated and
/// wrapped rather than range checked, while strings use `parseInt`.
fn gson_number_int(value: &serde_json::Number) -> i32 {
    if let Some(value) = value.as_i64() {
        return value as i32;
    }
    if let Some(value) = value.as_u64() {
        return value as i32;
    }
    if let Some(value) = value.as_f64() {
        // BigDecimals truncate toward zero and `intValue` keeps the low bits.
        return value as i128 as i32;
    }
    number_text(value)
        .parse::<f64>()
        .map(|value| value as i128 as i32)
        .unwrap_or(0)
}

fn gson_number_long(value: &serde_json::Number) -> i64 {
    if let Some(value) = value.as_i64() {
        return value;
    }
    if let Some(value) = value.as_u64() {
        return value as i64;
    }
    if let Some(value) = value.as_f64() {
        return value as i128 as i64;
    }
    number_text(value)
        .parse::<f64>()
        .map(|value| value as i128 as i64)
        .unwrap_or(0)
}

fn gson_int(value: &Value) -> Result<i32, GsonFieldError> {
    match value {
        Value::Number(value) => Ok(gson_number_int(value)),
        Value::String(value) => value
            .parse::<i32>()
            .map_err(|_| GsonFieldError::BadRequest(format!("For input string: \"{value}\""))),
        Value::Bool(value) => Err(GsonFieldError::BadRequest(format!(
            "For input string: \"{value}\""
        ))),
        Value::Array(values) if values.len() == 1 => gson_int(&values[0]),
        _ => Err(GsonFieldError::Server),
    }
}

fn gson_long(value: &Value) -> Result<i64, GsonFieldError> {
    match value {
        Value::Number(value) => Ok(gson_number_long(value)),
        Value::String(value) => value
            .parse::<i64>()
            .map_err(|_| GsonFieldError::BadRequest(format!("For input string: \"{value}\""))),
        Value::Bool(value) => Err(GsonFieldError::BadRequest(format!(
            "For input string: \"{value}\""
        ))),
        Value::Array(values) if values.len() == 1 => gson_long(&values[0]),
        _ => Err(GsonFieldError::Server),
    }
}

fn field_failed(error: GsonFieldError) -> Response {
    match error {
        GsonFieldError::BadRequest(message) => bad_request(&message),
        GsonFieldError::Server => dashboard_failed(),
    }
}

fn string_field(body: &Map<String, Value>, key: &str) -> Result<String, GsonFieldError> {
    match body.get(key) {
        None | Some(Value::Null) => Ok(String::new()),
        Some(value) => gson_string(value),
    }
}

fn integer_field(
    body: &Map<String, Value>,
    key: &str,
    fallback: i32,
) -> Result<i32, GsonFieldError> {
    match body.get(key) {
        None => Ok(fallback),
        Some(value) => gson_int(value),
    }
}

fn long_field(body: &Map<String, Value>, key: &str) -> Result<i64, GsonFieldError> {
    match body.get(key) {
        None => Ok(0),
        Some(value) => gson_long(value),
    }
}

fn number_field(body: &Map<String, Value>, key: &str) -> Result<f64, String> {
    body.get(key)
        .and_then(Value::as_f64)
        .ok_or_else(|| format!("Expected a number for {key}"))
}

fn price_number(body: &Map<String, Value>, key: &str) -> Result<i64, String> {
    let number = number_field(body, key)?;
    if number.fract() != 0.0 || number < i32::MIN as f64 || number > i32::MAX as f64 {
        return Err(format!("Expected a whole number within range for {key}"));
    }
    Ok(number as i64)
}

fn pricing_from(body: &Map<String, Value>, group: String) -> Result<Pricing, String> {
    Ok(Pricing {
        group,
        tier: price_number(body, "tier")?,
        rule: Rule {
            start: number_field(body, "start")?,
            lowest: number_field(body, "lowest")?,
            highest: number_field(body, "highest")?,
            daily_sales: number_field(body, "daily_sales")?,
            daily_rise: number_field(body, "daily_rise")?,
        },
        revision: price_number(body, "revision")?,
    })
}

fn tuning_from(body: &Map<String, Value>) -> Result<TuningChange, String> {
    Ok(TuningChange {
        tuning: Tuning {
            income: number_field(body, "income")?,
            demand: number_field(body, "demand")?,
        },
        gold: match body.get("gold") {
            None | Some(Value::Null) => None,
            Some(_) => Some(number_field(body, "gold")?),
        },
        endless: match body.get("endless") {
            None | Some(Value::Null) => false,
            Some(Value::Bool(endless)) => *endless,
            Some(_) => return Err("Expected true or false for endless".to_string()),
        },
        revision: price_number(body, "revision")?,
    })
}

pub(crate) async fn await_inventory<F>(state: &AdminState, build: F) -> Result<(), Response>
where
    F: FnOnce(InventoryAdminReply) -> InventoryEvent,
{
    let (sender, receiver) = tokio::sync::oneshot::channel();
    state.sim.send(Event::Inventory(build(sender)));
    match tokio::time::timeout(Duration::from_secs(6), receiver).await {
        Ok(Ok(Ok(()))) => Ok(()),
        Ok(Ok(Err(message))) => Err(bad_request(&safe_message(&message))),
        Ok(Err(_)) => Err(dashboard_failed()),
        Err(_) => Err(loop_busy()),
    }
}

pub(crate) async fn await_admin<F>(state: &AdminState, build: F) -> Response
where
    F: FnOnce(AdminReply) -> AdminEvent,
{
    let (sender, receiver) = tokio::sync::oneshot::channel();
    state.sim.send(Event::Admin(build(sender)));
    match tokio::time::timeout(Duration::from_secs(6), receiver).await {
        Ok(Ok(Ok(value))) => json_response(StatusCode::OK, value),
        Ok(Ok(Err(AdminFailure::Invalid(message)))) => bad_request(&safe_message(&message)),
        Ok(Ok(Err(AdminFailure::Internal(_)))) | Ok(Err(_)) => dashboard_failed(),
        Err(_) => loop_busy(),
    }
}

pub(crate) fn safe_message(message: &str) -> String {
    message.chars().take(300).collect()
}

fn loop_busy() -> Response {
    json_response(
        StatusCode::SERVICE_UNAVAILABLE,
        json!({"error": "game loop is busy; retry the dashboard action"}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn labels_and_uuids_match_the_dashboard_rules() {
        assert_eq!(
            label_snake("black_dragon_brood_fire"),
            "Black Dragon Brood Fire"
        );
        assert_eq!(label_snake("cape"), "Cape");
        assert_eq!(
            java_uuid("00000000-0000-0000-0000-000000000000").unwrap(),
            "00000000-0000-0000-0000-000000000000"
        );
        assert_eq!(
            java_uuid("1-1-1-1-1").unwrap(),
            "00000001-0001-0001-0001-000000000001"
        );
        assert_eq!(
            java_uuid("FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF").unwrap(),
            "ffffffff-ffff-ffff-ffff-ffffffffffff"
        );
        assert_eq!(
            java_uuid("00000000-0000-0000-0000-00000000000").unwrap(),
            "00000000-0000-0000-0000-000000000000"
        );
        assert_eq!(
            java_uuid("not-a-uuid").unwrap_err(),
            "Invalid UUID string: not-a-uuid"
        );
        assert_eq!(
            java_uuid("000000000-0000-0000-0000-000000000000").unwrap_err(),
            "UUID string too large"
        );
        assert_eq!(
            java_uuid("1-2-3-4-").unwrap_err(),
            "For input string: \"\" under radix 16"
        );
    }

    #[test]
    fn pricing_requires_every_number() {
        let body: Map<String, Value> = serde_json::from_value(json!({
            "group": "weapon",
            "tier": 2,
            "start": 1.5,
            "lowest": 0.5,
            "highest": 8,
            "daily_sales": 2,
            "daily_rise": 0.15,
            "revision": 7,
        }))
        .unwrap();
        let pricing = pricing_from(&body, "weapon".to_string()).unwrap();
        assert_eq!(pricing.key(), "weapon2");
        assert_eq!(pricing.rule.start, 1.5);
        assert_eq!(pricing.rule.daily_rise, 0.15);

        let mut broken = body.clone();
        broken.remove("daily_rise");
        assert_eq!(
            pricing_from(&broken, "weapon".to_string()).unwrap_err(),
            "Expected a number for daily_rise"
        );
        let mut broken = body;
        broken.insert("tier".to_string(), json!(2.5));
        assert_eq!(
            pricing_from(&broken, "weapon".to_string()).unwrap_err(),
            "Expected a whole number within range for tier"
        );
    }

    #[test]
    fn a_purse_change_may_leave_the_gold_alone() {
        let body = |text: &str| -> Map<String, Value> { serde_json::from_str(text).unwrap() };
        let change = tuning_from(&body(r#"{"income":2500,"demand":0.5,"revision":0}"#)).unwrap();
        assert_eq!((change.tuning.demand, change.gold), (0.5, None));
        assert!(!change.endless);
        let all = r#"{"income":2500,"demand":1,"revision":3,"gold":0,"endless":true}"#;
        let change = tuning_from(&body(all)).unwrap();
        assert_eq!((change.gold, change.endless), (Some(0.0), true));
        assert!(tuning_from(&body(r#"{"income":"x","demand":1,"revision":0}"#)).is_err());
    }
}
