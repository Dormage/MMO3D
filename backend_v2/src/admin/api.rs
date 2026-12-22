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
use crate::events::admin::{AdminEvent, AdminFailure, AdminReply};
use crate::events::inventory::AdminReply as InventoryAdminReply;
use crate::events::{Event, InventoryEvent};
use crate::game::models::inventory::{market_type, market_types};
use crate::storage::market::{MarketType, Pricing};

pub(super) async fn players(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    json_response(StatusCode::OK, Value::Array(state.live.players()))
}

pub(super) async fn monsters(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    json_response(StatusCode::OK, Value::Array(state.live.monsters()))
}

pub(super) async fn accounts(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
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
    let rows: Vec<Value> = rows
        .into_iter()
        .map(|mut row| {
            let id = row.get("character_id").and_then(Value::as_i64).unwrap_or(0);
            let online = by_id.contains_key(&id);
            if let Some(object) = row.as_object_mut() {
                object.insert("online".to_string(), json!(online));
                if let Some(live) = by_id.get(&id) {
                    for key in ["region", "x", "z", "height", "gold", "bank_gold"] {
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
    let id = params
        .get("id")
        .and_then(|value| value.parse::<i64>().ok())
        .unwrap_or(-1);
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
        if let Some(inventory) = live.get("inventory").and_then(Value::as_object) {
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
    let slots = root.get("slots").cloned().unwrap_or_else(|| json!({}));
    row.insert(
        "equipment".to_string(),
        Value::Array(equipment_rows(&state, &slots)),
    );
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
                "tier": tier,
                "id": grade.id,
                "name": grade.name,
                "stats": Value::Object(grade.stats),
                "editable": true,
            }));
        }
    }
    for (key, id) in state.catalogs.items.materials() {
        rows.push(json!({
            "key": key,
            "slot": "material",
            "tier": 1,
            "id": id,
            "name": label_snake(key),
            "stats": {},
            "editable": false,
        }));
    }
    for (special, slot, base_id) in [("cape", "back", -200), ("gloves", "gloves", -210)] {
        for tier in 1..=6 {
            rows.push(json!({
                "key": special,
                "slot": slot,
                "tier": tier,
                "id": base_id - tier,
                "name": format!("{} T{tier}", label_snake(special)),
                "stats": {},
                "editable": false,
            }));
        }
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
    let character_id = params
        .get("characterId")
        .and_then(|value| value.parse::<i64>().ok())
        .unwrap_or(0);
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
    let before = params
        .get("before")
        .and_then(|value| value.parse::<i64>().ok())
        .unwrap_or(0);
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
    let offset = params
        .get("offset")
        .and_then(|value| value.parse::<i64>().ok())
        .unwrap_or(0);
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
        Err(error) => bad_request(&error.to_string()),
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
    let tier = params
        .get("tier")
        .and_then(|value| value.parse::<i64>().ok())
        .unwrap_or(0);
    let hours = params
        .get("hours")
        .and_then(|value| value.parse::<i64>().ok())
        .unwrap_or(24);
    match state.market.trends(key, tier, hours) {
        Ok(trends) => json_response(
            StatusCode::OK,
            serde_json::to_value(trends).unwrap_or_else(|_| json!({})),
        ),
        Err(error) => bad_request(&error.to_string()),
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
    if !valid_uuid(id) {
        return bad_request("Invalid UUID string.");
    }
    match state.market.history(id) {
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
    json_response(StatusCode::BAD_REQUEST, json!({"error": message}))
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
        let tier = item.get("tier").and_then(Value::as_i64).unwrap_or(1) as i32;
        let name = state
            .catalogs
            .items
            .gear_tier(key, tier)
            .map(|tier| tier.name)
            .unwrap_or_else(|| key.to_string());
        rows.push(json!({
            "slot": slot,
            "key": key,
            "tier": tier,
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
        let tier = item.get("tier").and_then(Value::as_i64).unwrap_or(1) as i32;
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

fn valid_uuid(value: &str) -> bool {
    if value.len() != 36 {
        return false;
    }
    value.bytes().enumerate().all(|(index, byte)| {
        if matches!(index, 8 | 13 | 18 | 23) {
            byte == b'-'
        } else {
            byte.is_ascii_hexdigit()
        }
    })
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
    let username = string_field(&body, "username");
    let password = string_field(&body, "password");
    let character_name = string_field(&body, "characterName");
    let character_name = (!character_name.is_empty()).then_some(character_name);
    await_admin(&state, |reply| AdminEvent::CreateAccount {
        username,
        password,
        character_name,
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
    let id = integer_field(&body, "characterId", -1);
    let key = string_field(&body, "key");
    let tier = integer_field(&body, "tier", -1);
    let count = integer_field(&body, "count", -1);
    match await_inventory(&state, |reply| InventoryEvent::AdminGive {
        id: id as i64,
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
    let id = integer_field(&body, "characterId", -1);
    let amount = body.get("amount").and_then(Value::as_i64).unwrap_or(0);
    match await_inventory(&state, |reply| InventoryEvent::AdminAdjustGold {
        id: id as i64,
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

pub(super) async fn edit_item(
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
    let Some(stats) = body.get("stats").and_then(Value::as_object).cloned() else {
        return bad_request("Stats are required.");
    };
    let key = string_field(&body, "key");
    let tier = integer_field(&body, "tier", -1);
    let name = string_field(&body, "name");
    let name = (!name.is_empty()).then_some(name);
    await_admin(&state, |reply| AdminEvent::EditGear {
        key,
        tier,
        name,
        stats,
        reply,
    })
    .await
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
    let pricing = match pricing_from(&body) {
        Ok(pricing) => pricing,
        Err(message) => return bad_request(&message),
    };
    await_admin(&state, |reply| AdminEvent::ConfigureMarket {
        pricing,
        reply,
    })
    .await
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
    let Some(id) = body
        .get("id")
        .and_then(Value::as_str)
        .map(ToString::to_string)
    else {
        return bad_request("Quest save needs id, revision and quest.");
    };
    let Some(quest) = body.get("quest").and_then(Value::as_object).cloned() else {
        return bad_request("Quest save needs id, revision and quest.");
    };
    let Some(revision) = body
        .get("revision")
        .and_then(Value::as_i64)
        .and_then(|value| i32::try_from(value).ok())
    else {
        return bad_request("Quest save needs id, revision and quest.");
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

fn request_body(body: &[u8]) -> Result<Map<String, Value>, Response> {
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

fn string_field(body: &Map<String, Value>, key: &str) -> String {
    match body.get(key) {
        Some(Value::String(value)) => value.clone(),
        Some(Value::Number(value)) => value.to_string(),
        Some(Value::Bool(value)) => value.to_string(),
        _ => String::new(),
    }
}

fn integer_field(body: &Map<String, Value>, key: &str, fallback: i32) -> i32 {
    body.get(key)
        .and_then(|value| {
            value
                .as_i64()
                .or_else(|| value.as_str().and_then(|text| text.parse::<i64>().ok()))
        })
        .and_then(|value| i32::try_from(value).ok())
        .unwrap_or(fallback)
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

fn pricing_from(body: &Map<String, Value>) -> Result<Pricing, String> {
    Ok(Pricing {
        group: string_field(body, "group"),
        tier: price_number(body, "tier")?,
        base: price_number(body, "base")?,
        min: price_number(body, "min")?,
        max: price_number(body, "max")?,
        daily_target: price_number(body, "dailyTarget")?,
        growth: number_field(body, "growth")?,
        revision: price_number(body, "revision")?,
    })
}

async fn await_inventory<F>(state: &AdminState, build: F) -> Result<(), Response>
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
        assert!(valid_uuid("00000000-0000-0000-0000-000000000000"));
        assert!(!valid_uuid("00000000-0000-0000-0000-00000000000"));
        assert!(!valid_uuid("00000000:0000:0000:0000:000000000000"));
    }

    #[test]
    fn pricing_requires_whole_numbers_and_growth() {
        let body: Map<String, Value> = serde_json::from_value(json!({
            "group": "weapon",
            "tier": 2,
            "base": 100,
            "min": 50,
            "max": 200,
            "dailyTarget": 10,
            "growth": 1.5,
            "revision": 7,
        }))
        .unwrap();
        let pricing = pricing_from(&body).unwrap();
        assert_eq!(pricing.key(), "weapon2");
        assert_eq!(pricing.base, 100);
        assert_eq!(pricing.growth, 1.5);

        let mut broken = body.clone();
        broken.remove("growth");
        assert_eq!(
            pricing_from(&broken).unwrap_err(),
            "Expected a number for growth"
        );
        let mut broken = body;
        broken.insert("tier".to_string(), json!(2.5));
        assert_eq!(
            pricing_from(&broken).unwrap_err(),
            "Expected a whole number within range for tier"
        );
    }
}
