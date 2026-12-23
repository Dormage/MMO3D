//! `AUCTION_LISTINGS`: one page of the open auction book.

use serde::Serialize;

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_json};

#[derive(Debug, Serialize)]
pub struct Listing {
    pub id: i64,
    pub key: String,
    pub tier: i64,
    pub count: i64,
    pub price: i64,
    pub sell: bool,
    pub mine: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    #[serde(rename = "craftedBy")]
    pub crafted_by: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct AuctionListings {
    pub reset: bool,
    pub last: bool,
    pub traded: bool,
    pub rows: Vec<Listing>,
}

impl NetEncodable for AuctionListings {
    fn message_type(&self) -> MessageType {
        MessageType::AuctionListings
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_json(out, self)
    }
}
