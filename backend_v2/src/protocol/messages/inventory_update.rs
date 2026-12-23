//! `INVENTORY_UPDATE`: full bag snapshots and auction receipts.

use std::collections::BTreeMap;

use serde::Serialize;

use crate::game::models::inventory::Bag;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_json};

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
struct SnapshotState<'a> {
    #[serde(flatten)]
    bag: &'a Bag,
    #[serde(rename = "marketQuotes", skip_serializing_if = "Option::is_none")]
    market_quotes: Option<&'a BTreeMap<String, i64>>,
}

#[derive(Serialize)]
struct SnapshotBody<'a> {
    state: SnapshotState<'a>,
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

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        match self {
            Self::Snapshot {
                bag,
                message,
                quotes,
            } => write_json(
                out,
                &SnapshotBody {
                    state: SnapshotState {
                        bag: *bag,
                        market_quotes: *quotes,
                    },
                    message: *message,
                },
            ),
            Self::Receipt { bag, left, paid } => write_json(
                out,
                &ReceiptBody {
                    state: *bag,
                    message: "",
                    receipt: Receipt {
                        left: *left,
                        paid: *paid,
                    },
                },
            ),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::NetEncodable;

    #[test]
    fn snapshot_keeps_bag_fields_and_appends_quotes() {
        let bag = Bag::default();
        let mut quotes = BTreeMap::new();
        quotes.insert("wood_log".to_string(), 12);
        let message = InventoryUpdate::Snapshot {
            bag: &bag,
            message: "",
            quotes: Some(&quotes),
        };
        let text = String::from_utf8(message.payload().unwrap()).unwrap();
        assert_eq!(
            text,
            r#"{"state":{"rev":0,"serial":0,"gold":0,"bank_gold":0,"milledAt":0,"slots":{},"vault":{},"drops":{},"marketQuotes":{"wood_log":12}},"message":""}"#
        );
    }
}
