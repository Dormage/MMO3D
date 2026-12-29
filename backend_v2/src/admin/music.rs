//! The Music page.

use axum::body::Bytes;
use axum::extract::State;
use axum::http::{HeaderMap, Method};
use axum::response::Response;
use serde_json::Value;

use super::api::{await_admin, bad_request, request_body, require_json};
use super::{AdminState, method_not_allowed};
use crate::events::admin::AdminEvent;

pub(super) async fn overview(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    await_admin(&state, |reply| AdminEvent::Music { reply }).await
}

pub(super) async fn save(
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
    match serde_json::from_value(Value::Object(body)) {
        Ok(draft) => await_admin(&state, |reply| AdminEvent::MusicSave { draft, reply }).await,
        Err(_) => bad_request("Invalid music list."),
    }
}
