//! Changes to one character from the Players page.

use axum::body::Bytes;
use axum::extract::State;
use axum::http::{HeaderMap, Method, StatusCode};
use axum::response::Response;
use serde::Deserialize;
use serde_json::json;

use super::api::{await_admin, await_inventory, bad_request, require_json};
use super::{AdminState, json_response, method_not_allowed};
use crate::events::InventoryEvent;
use crate::events::admin::AdminEvent;
use crate::game::models::inventory::AdminEdit;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Edit {
    character_id: i64,
    #[serde(flatten)]
    edit: AdminEdit,
}

/// `POST /api/edit-bag`: add, remove or move one item.
pub(super) async fn edit_bag(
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
    let Ok(Edit { character_id, edit }) = serde_json::from_slice(&body) else {
        return bad_request("Invalid JSON request.");
    };
    let message = match &edit {
        AdminEdit::Add { .. } => "Item added.",
        AdminEdit::Remove { .. } => "Item removed.",
        AdminEdit::Move { .. } => "Item moved.",
    };
    let sent = await_inventory(&state, |reply| InventoryEvent::AdminEdit {
        id: character_id,
        edit,
        reply,
    });
    match sent.await {
        Ok(()) => json_response(StatusCode::OK, json!({"ok": true, "message": message})),
        Err(response) => response,
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Who {
    character_id: i64,
}

/// `POST /api/disconnect`: take a character out of the world.
pub(super) async fn disconnect(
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
    let Ok(who) = serde_json::from_slice::<Who>(&body) else {
        return bad_request("Invalid JSON request.");
    };
    await_admin(&state, |reply| AdminEvent::Disconnect {
        character: who.character_id,
        reply,
    })
    .await
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Suspension {
    character_id: i64,
    whole_account: bool,
    suspended: bool,
}

/// `POST /api/suspend`: keep a character or its account out, or let it back in.
pub(super) async fn suspend(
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
    let Ok(change) = serde_json::from_slice::<Suspension>(&body) else {
        return bad_request("Invalid JSON request.");
    };
    await_admin(&state, |reply| AdminEvent::Suspend {
        character: change.character_id,
        whole_account: change.whole_account,
        suspended: change.suspended,
        reply,
    })
    .await
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Names {
    character_id: i64,
    name: String,
    username: String,
}

/// `POST /api/rename`: new names for a character and its account.
pub(super) async fn rename(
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
    let Ok(names) = serde_json::from_slice::<Names>(&body) else {
        return bad_request("Invalid JSON request.");
    };
    await_admin(&state, |reply| AdminEvent::Rename {
        character: names.character_id,
        name: names.name.trim().to_string(),
        username: names.username.trim().to_string(),
        reply,
    })
    .await
}
