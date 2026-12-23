//! `INVENTORY_UPDATE`: full bag snapshots and auction receipts.

use std::collections::BTreeMap;

use serde::Serialize;

use crate::game::models::inventory::Bag;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, json_bytes, json_value};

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

#[derive(Serialize)]
struct SnapshotBody<'a> {
    state: &'a serde_json::Value,
    message: &'a str,
}

#[derive(Serialize)]
struct Receipt {
    left: i32,
    paid: i64,
}

#[derive(Serialize)]
struct ReceiptBody<'a> {
    state: &'a Bag,
    message: &'a str,
    receipt: Receipt,
}

impl NetEncodable for InventoryUpdate<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::InventoryUpdate
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        match self {
            Self::Snapshot {
                bag,
                message,
                quotes,
            } => {
                let mut state = json_value(*bag)?;
                if let Some(quotes) = quotes {
                    let object =
                        state
                            .as_object_mut()
                            .ok_or_else(|| ProtocolError::Serialization {
                                message: "bag did not serialize as an object".to_string(),
                            })?;
                    object.insert(
                        "marketQuotes".to_string(),
                        serde_json::to_value(quotes).map_err(|error| {
                            ProtocolError::Serialization {
                                message: error.to_string(),
                            }
                        })?,
                    );
                }
                json_bytes(&SnapshotBody {
                    state: &state,
                    message,
                })
            }
            Self::Receipt { bag, left, paid } => json_bytes(&ReceiptBody {
                state: bag,
                message: "",
                receipt: Receipt {
                    left: *left,
                    paid: *paid,
                },
            }),
        }
    }
}
