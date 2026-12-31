//! Local dashboard HTTP server.
//!
//! Serves the admin UI files from `backend_v2/admin` unchanged and exposes
//! the `/api` routes. Every route eventually mirrors the
//! Java `LocalAdminServer`. Reads go straight to shared state; writes will go
//! through the simulation loop.

use std::collections::HashMap;
use std::sync::Arc;

use axum::Router;
use axum::body::Body;
use axum::extract::{Path, Query, State};
use axum::http::{HeaderValue, Method, StatusCode, header};
use axum::response::Response;
use axum::routing::any;
use serde_json::{Value, json};
use tokio::net::TcpListener;

use crate::clock;
use crate::config::Config;
use crate::content::Catalogs;
use crate::content::regions;
use crate::events::Metrics;
use crate::protocol::net::ConnectionRegistry;
use crate::runtime::RuntimeInfo;
use crate::sim::{LiveStatus, SimHandle};
use crate::storage::Store;
use crate::storage::market::BlackMarket;

mod api;
pub(crate) mod bots;
mod music;
mod players;
pub(crate) mod preview;
pub(crate) mod resources;
mod world;

#[derive(Clone)]
pub struct AdminState {
    pub config: Arc<Config>,
    pub store: Arc<Store>,
    pub metrics: Arc<Metrics>,
    pub market: Arc<BlackMarket>,
    pub live: Arc<LiveStatus>,
    pub catalogs: Arc<Catalogs>,
    pub registry: Arc<ConnectionRegistry>,
    pub sim: SimHandle,
    pub runtime: Arc<RuntimeInfo>,
    pub editor_regions: Vec<String>,
    pub preview: Arc<std::sync::Mutex<preview::WorldPreview>>,
    pub leaderboard: Arc<tokio::sync::Mutex<Option<(i64, Value)>>>,
    pub bot_key: Option<String>,
    pub bot_program: bots::SharedProgram,
}

pub fn router(state: AdminState) -> Router {
    Router::new()
        .route("/admin", any(admin_index))
        .route("/admin/", any(admin_index))
        .route("/admin/{*path}", any(admin_asset))
        .route("/api/status", any(api_status))
        .route("/api/metrics", any(api_metrics))
        .route("/api/network", any(api_network))
        .route("/api/network/history", any(api_network_history))
        .route("/api/leaderboard", any(api::leaderboard))
        .route("/api/players", any(api::players))
        .route("/api/monster-gear", any(api::monster_gear))
        .route("/api/monster-drops", any(api::monster_drops))
        .route("/api/spawns", any(api::spawns))
        .route("/api/accounts", any(api::accounts))
        .route("/api/character", any(api::character))
        .route("/api/items", any(api::items))
        .route("/api/gold-ledger", any(api::gold_ledger))
        .route("/api/action-log", any(api::action_log))
        .route("/api/chat", any(api::chat))
        .route("/api/market", any(api::market))
        .route("/api/market/trends", any(api::market_trends))
        .route("/api/market/history", any(api::market_history))
        .route("/api/quests", any(api::quests))
        .route("/api/quests/save", any(api::quests_save))
        .route("/api/quest-voice", any(api::quest_voice))
        .route("/api/create-account", any(api::create_account))
        .route("/api/set-role", any(api::set_role))
        .route("/api/disconnect", any(players::disconnect))
        .route("/api/suspend", any(players::suspend))
        .route("/api/rename", any(players::rename))
        .route("/api/edit-bag", any(players::edit_bag))
        .route("/api/give-item", any(api::give_item))
        .route("/api/give-gold", any(api::give_gold))
        .route("/api/edit-item", any(api::edit_item))
        .route("/api/item-rules", any(api::item_rules))
        .route("/api/market/pricing", any(api::market_pricing))
        .route("/api/market/tuning", any(api::market_tuning))
        .route("/api/resources", any(resources::overview))
        .route("/api/music", any(music::overview))
        .route("/api/music/save", any(music::save))
        .route("/api/bots", any(bots::overview))
        .route("/api/bots/change", any(bots::change))
        .route("/api/bots/sync", any(bots::sync))
        .route("/api/world/", any(world::route_empty))
        .route("/api/world/{*path}", any(world::route))
        .fallback(not_found)
        .with_state(state)
}

pub async fn serve(listener: TcpListener, state: AdminState) {
    if let Err(error) = axum::serve(listener, router(state)).await {
        eprintln!("[admin] server stopped: {error}");
    }
}

pub(super) fn json_response(status: StatusCode, value: Value) -> Response {
    let body = serde_json::to_vec(&value).unwrap_or_else(|_| b"{}".to_vec());
    let mut response = Response::new(Body::from(body));
    *response.status_mut() = status;
    let headers = response.headers_mut();
    headers.insert(
        header::CONTENT_TYPE,
        HeaderValue::from_static("application/json; charset=utf-8"),
    );
    headers.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    headers.insert(
        "X-Content-Type-Options",
        HeaderValue::from_static("nosniff"),
    );
    response
}

pub(super) fn method_not_allowed() -> Response {
    json_response(
        StatusCode::METHOD_NOT_ALLOWED,
        json!({"error": "method not allowed"}),
    )
}

async fn not_found() -> Response {
    json_response(StatusCode::NOT_FOUND, json!({"error": "not found"}))
}

async fn api_status(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    demand_live(&state).await;
    json_response(StatusCode::OK, status_value(&state))
}

fn status_value(state: &AdminState) -> Value {
    let bot_accounts = state.store.bot_accounts().unwrap_or_else(|error| {
        eprintln!("[admin] bot accounts: {error:#}");
        Default::default()
    });
    let (bots, players): (Vec<_>, Vec<_>) = state.live.players().into_iter().partition(|player| {
        player
            .get("account_id")
            .and_then(Value::as_i64)
            .is_some_and(|id| bot_accounts.contains(&id))
    });
    let monsters = state.live.monsters();
    let region_rows: Vec<Value> = regions::ALL
        .iter()
        .map(|region| {
            let here = |rows: &[Value]| {
                rows.iter()
                    .filter(|row| row.get("region").and_then(Value::as_str) == Some(*region))
                    .count()
            };
            json!({
                "region": region,
                "players": here(&players),
                "bots": here(&bots),
                "monsters": here(&monsters),
            })
        })
        .collect();
    json!({
        "summary": {
            "version": env!("CARGO_PKG_VERSION"),
            "uptime_seconds": state.runtime.started.elapsed().as_secs(),
            "simulation_tick": state.live.tick(),
            "online_players": players.len(),
            "online_bots": bots.len(),
            "active_monsters": monsters.len(),
            "regions": regions::ALL.len(),
            "websocket_port": state.runtime.websocket_port.to_string(),
            "database": state.runtime.database.display().to_string(),
            "dashboard": format!("localhost:{}", state.runtime.dashboard_port),
            "event_metrics": if state.metrics.is_enabled() { "running" } else { "disabled" },
        },
        "regions": region_rows,
        "updated_at": clock::now_ms(),
    })
}

async fn api_metrics(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    json_response(StatusCode::OK, state.metrics.snapshot())
}

async fn api_network(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    json_response(StatusCode::OK, state.registry.network_snapshot())
}

/// `GET /api/network/history?seconds=300`: traffic rates of the last seconds.
async fn api_network_history(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let seconds = params
        .get("seconds")
        .and_then(|value| value.parse().ok())
        .unwrap_or(300);
    json_response(StatusCode::OK, state.registry.network_history(seconds))
}

async fn admin_index(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    demand_live(&state).await;
    serve_asset(&state, "index.html").await
}

async fn demand_live(state: &AdminState) {
    if state.live.mark_dashboard_read() {
        let before = state.live.published();
        state.live.wait_for_publish(before).await;
    }
}

async fn demand_character(state: &AdminState, id: i64) {
    if state.live.mark_character_read(id) {
        let before = state.live.published();
        state.live.wait_for_publish(before).await;
    }
}

async fn admin_asset(
    State(state): State<AdminState>,
    Path(path): Path<String>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let file = match path.as_str() {
        "admin.css" | "items.js" | "world.js" | "market.js" | "admin.js" | "quests.js" | "monsters.js"
        | "drops.js" | "bots.js" | "players.js" | "network.js" | "resources.js" | "music.js" => {
            path.as_str()
        }
        other if is_picture(other) => other,
        other if map_picture(other).is_some() => return serve_map(&state, other).await,
        other if is_item_icon(other) => return serve_item_icon(&state, other).await,
        _ => return json_response(StatusCode::NOT_FOUND, json!({"error": "not found"})),
    };
    serve_asset(&state, file).await
}

/// Pictures that belong to the dashboard itself.
fn is_picture(path: &str) -> bool {
    let Some(name) = path
        .strip_prefix("monsters/")
        .or_else(|| path.strip_prefix("inventory/"))
    else {
        return false;
    };
    let Some(stem) = name.strip_suffix(".webp") else {
        return false;
    };
    !stem.is_empty()
        && stem
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_')
}

/// The map seen from straight above, named after its region.
fn map_picture(path: &str) -> Option<&str> {
    path.strip_prefix("maps/")?
        .strip_suffix(".jpg")
        .filter(|region| regions::code(region) != 0)
}

/// The world map of the game brings most pictures. The dashboard has its own
/// for the maps that are left out there.
async fn serve_map(state: &AdminState, path: &str) -> Response {
    let name = path.trim_start_matches("maps/");
    let shared = state.config.root.join("assets/world_map").join(name);
    let own = state.config.admin_dir.join(path);
    let bytes = match tokio::fs::read(&shared).await {
        Ok(bytes) => Ok(bytes),
        Err(_) => tokio::fs::read(&own).await,
    };
    let Ok(bytes) = bytes else {
        return json_response(StatusCode::NOT_FOUND, json!({"error": "no such picture"}));
    };
    picture_response(bytes, "image/jpeg")
}

/// Item icons are the same files the game client uses.
fn is_item_icon(path: &str) -> bool {
    path.strip_prefix("items/")
        .and_then(|name| name.strip_suffix(".png"))
        .is_some_and(|stem| {
            !stem.is_empty()
                && stem
                    .bytes()
                    .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_')
        })
}

async fn serve_item_icon(state: &AdminState, path: &str) -> Response {
    let name = path.trim_start_matches("items/");
    let file = state.config.root.join("assets/ui/equipment").join(name);
    let Ok(bytes) = tokio::fs::read(&file).await else {
        return json_response(StatusCode::NOT_FOUND, json!({"error": "no such icon"}));
    };
    picture_response(bytes, "image/png")
}

fn picture_response(bytes: Vec<u8>, kind: &'static str) -> Response {
    let mut response = Response::new(Body::from(bytes));
    let headers = response.headers_mut();
    headers.insert(header::CONTENT_TYPE, HeaderValue::from_static(kind));
    headers.insert(
        header::CACHE_CONTROL,
        HeaderValue::from_static("max-age=3600"),
    );
    headers.insert(
        "X-Content-Type-Options",
        HeaderValue::from_static("nosniff"),
    );
    response
}

async fn serve_asset(state: &AdminState, file: &str) -> Response {
    let path = state.config.admin_dir.join(file);
    let bytes = match tokio::fs::read(&path).await {
        Ok(bytes) => bytes,
        Err(_) => {
            return json_response(
                StatusCode::NOT_FOUND,
                json!({"error": "dashboard resource missing"}),
            );
        }
    };
    let content_type = if file.ends_with(".webp") {
        "image/webp"
    } else if file.ends_with(".html") {
        "text/html; charset=utf-8"
    } else if file.ends_with(".css") {
        "text/css; charset=utf-8"
    } else {
        "application/javascript; charset=utf-8"
    };
    let mut response = Response::new(Body::from(bytes));
    let headers = response.headers_mut();
    headers.insert(header::CONTENT_TYPE, HeaderValue::from_static(content_type));
    headers.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    headers.insert(
        "X-Content-Type-Options",
        HeaderValue::from_static("nosniff"),
    );
    headers.insert("X-Frame-Options", HeaderValue::from_static("DENY"));
    headers.insert(
        header::CONTENT_SECURITY_POLICY,
        HeaderValue::from_static(
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:",
        ),
    );
    response
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pictures_are_restricted_to_flat_webp_names() {
        assert!(is_picture("monsters/goblin.webp"));
        assert!(is_picture("monsters/red_dragon_2.webp"));
        assert!(is_picture("inventory/frame_1.webp"));
        assert!(!is_picture("monsters/../admin.js"));
        assert!(!is_picture("monsters/Goblin.webp"));
        assert!(!is_picture("monsters/.webp"));
        assert!(!is_picture("monsters/goblin.png"));
        assert!(!is_picture("admin.js"));
        assert!(is_item_icon("items/arming_sword.png"));
        assert!(!is_item_icon("items/../secret.png"));
        assert!(!is_item_icon("items/.png"));
        assert_eq!(map_picture("maps/town.jpg"), Some("town"));
        assert!(map_picture("maps/../admin.js").is_none());
        assert!(map_picture("maps/atlantis.jpg").is_none());
    }
}
