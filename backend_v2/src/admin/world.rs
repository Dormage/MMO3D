//! `/api/world/*` map editor routes, matching Java `LocalAdminServer`.

use axum::body::to_bytes;
use axum::extract::{Path, Request, State};
use axum::http::{Method, StatusCode};
use axum::response::Response;
use serde::Deserialize;
use serde_json::{Map, Value, json};

use crate::admin::api::{await_admin, bad_request, dashboard_failed, require_json, safe_message};
use crate::admin::preview::PreviewError;
use crate::admin::{AdminState, json_response, method_not_allowed};
use crate::events::admin::AdminEvent;
use crate::game::models::npc::{Draft as NpcDraft, Row};
use crate::game::models::safe_zone::SafeDraft;
use crate::game::models::teleport::TeleportDraft;
use crate::game::services::gathering::GatheringLayoutDraft;
use crate::game::services::population::MonsterLayoutDraft;

/// Room for every spawn point that fits on a map 2 m apart.
const LAYOUT_BYTES: usize = 8 << 20;

pub(super) async fn route(
    State(state): State<AdminState>,
    Path(path): Path<String>,
    request: Request,
) -> Response {
    handle(state, path, request).await
}

pub(super) async fn route_empty(State(state): State<AdminState>, request: Request) -> Response {
    handle(state, String::new(), request).await
}

async fn handle(state: AdminState, path: String, request: Request) -> Response {
    let method = request.method().clone();
    let headers = request.headers().clone();
    let parts: Vec<&str> = path.split('/').collect();
    let region = parts.first().copied().unwrap_or("");
    if region == "regions" && parts.len() == 1 {
        if method != Method::GET {
            return method_not_allowed();
        }
        return await_admin(&state, |reply| AdminEvent::WorldRegions { reply }).await;
    }
    let known = state.editor_regions.iter().any(|name| name == region);
    if !known || parts.len() > 2 {
        return json_response(StatusCode::NOT_FOUND, json!({"error": "Unknown map"}));
    }
    if parts.len() == 1 {
        if method != Method::GET {
            return method_not_allowed();
        }
        let region = region.to_string();
        return await_admin(&state, move |reply| AdminEvent::WorldMap { region, reply }).await;
    }
    let operation = parts[1];
    match operation {
        "preview" => {
            if method != Method::POST {
                return method_not_allowed();
            }
            if let Err(response) = require_json(&headers) {
                return response;
            }
            let body = match read_body(request, LAYOUT_BYTES).await {
                Ok(body) => body,
                Err(response) => return response,
            };
            let body = match body_object(body, LAYOUT_BYTES) {
                Ok(body) => body,
                Err(response) => return response,
            };
            let outcome = {
                let mut preview = match state.preview.lock() {
                    Ok(guard) => guard,
                    Err(_) => return dashboard_failed(),
                };
                preview.request(&state.config, region, &body)
            };
            match outcome {
                Ok(value) => json_response(StatusCode::OK, value),
                Err(PreviewError::Invalid(message)) => bad_request(&safe_message(&message)),
                Err(PreviewError::Internal(error)) => {
                    eprintln!("[admin] world preview failed: {error}");
                    dashboard_failed()
                }
            }
        }
        "live" => {
            if method != Method::GET {
                return method_not_allowed();
            }
            super::demand_live(&state).await;
            json_response(StatusCode::OK, state.live.editor_live(region))
        }
        "save" | "resources" | "npcs" | "safe" | "teleports" => {
            if method != Method::POST {
                return method_not_allowed();
            }
            if let Err(response) = require_json(&headers) {
                return response;
            }
            let limit = if operation == "npcs" {
                65_536
            } else {
                LAYOUT_BYTES
            };
            let body = match read_body(request, limit).await {
                Ok(body) => body,
                Err(response) => return response,
            };
            let body = match body_object(body, limit) {
                Ok(body) => body,
                Err(response) => return response,
            };
            let region = region.to_string();
            match operation {
                "npcs" => {
                    let draft = match npc_draft(body) {
                        Ok(draft) => draft,
                        Err(()) => return bad_request("Invalid layout."),
                    };
                    await_admin(&state, move |reply| AdminEvent::WorldNpcs {
                        region,
                        draft,
                        reply,
                    })
                    .await
                }
                "teleports" => {
                    let draft: TeleportDraft = match serde_json::from_value(Value::Object(body)) {
                        Ok(draft) => draft,
                        Err(_) => return bad_request("Invalid layout."),
                    };
                    await_admin(&state, move |reply| AdminEvent::WorldTeleports {
                        draft,
                        reply,
                    })
                    .await
                }
                "safe" => {
                    let draft: SafeDraft = match serde_json::from_value(Value::Object(body)) {
                        Ok(draft) => draft,
                        Err(_) => return bad_request("Invalid layout."),
                    };
                    await_admin(&state, move |reply| AdminEvent::WorldSafe {
                        region,
                        draft,
                        reply,
                    })
                    .await
                }
                "resources" => {
                    let draft: GatheringLayoutDraft =
                        match serde_json::from_value(Value::Object(body)) {
                            Ok(draft) => draft,
                            Err(_) => return bad_request("Invalid layout."),
                        };
                    await_admin(&state, move |reply| AdminEvent::WorldResources {
                        region,
                        draft,
                        reply,
                    })
                    .await
                }
                _ => {
                    let draft: MonsterLayoutDraft =
                        match serde_json::from_value(Value::Object(body)) {
                            Ok(draft) => draft,
                            Err(_) => return bad_request("Invalid layout."),
                        };
                    await_admin(&state, move |reply| AdminEvent::WorldSave {
                        region,
                        draft,
                        reply,
                    })
                    .await
                }
            }
        }
        _ => json_response(StatusCode::NOT_FOUND, json!({"error": "Unknown operation"})),
    }
}

async fn read_body(request: Request, limit: usize) -> Result<Vec<u8>, Response> {
    match to_bytes(request.into_body(), limit + 1).await {
        Ok(bytes) if bytes.len() > limit => Err(bad_request("Request is too large.")),
        Ok(bytes) => Ok(bytes.to_vec()),
        Err(_) => Err(bad_request("Request is too large.")),
    }
}

fn body_object(bytes: Vec<u8>, limit: usize) -> Result<Map<String, Value>, Response> {
    if bytes.len() > limit {
        return Err(bad_request("Request is too large."));
    }
    let value: Value =
        serde_json::from_slice(&bytes).map_err(|_| bad_request("Invalid JSON request."))?;
    match value {
        Value::Object(object) => Ok(object),
        _ => Err(bad_request("Invalid JSON request.")),
    }
}

#[derive(Debug, Deserialize)]
struct NpcRowRaw {
    #[serde(default)]
    id: i32,
    #[serde(default)]
    key: Option<String>,
    #[serde(default)]
    x: f64,
    #[serde(default)]
    z: f64,
    #[serde(default)]
    height: f64,
    #[serde(default)]
    yaw: f64,
}

#[derive(Debug, Deserialize)]
struct NpcDraftRaw {
    #[serde(default)]
    revision: Option<String>,
    #[serde(default)]
    sites: Option<Vec<Option<NpcRowRaw>>>,
}

fn npc_draft(body: Map<String, Value>) -> Result<NpcDraft, ()> {
    let raw: NpcDraftRaw = serde_json::from_value(Value::Object(body)).map_err(|_| ())?;
    let sites = raw.sites.map(|rows| {
        rows.into_iter()
            .map(|row| match row {
                Some(row) => Row {
                    id: row.id,
                    key: row.key.unwrap_or_default(),
                    x: row.x,
                    z: row.z,
                    height: row.height,
                    yaw: row.yaw,
                },
                None => Row {
                    id: 0,
                    key: String::new(),
                    x: 0.0,
                    z: 0.0,
                    height: 0.0,
                    yaw: 0.0,
                },
            })
            .collect()
    });
    Ok(NpcDraft {
        revision: raw.revision,
        sites,
    })
}
