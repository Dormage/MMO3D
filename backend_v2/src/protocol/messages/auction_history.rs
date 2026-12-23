//! `AUCTION_HISTORY`: aggregated fill buckets for one item and window.

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::auction::History;

use super::{NetEncodable, json_bytes};

impl NetEncodable for History {
    fn message_type(&self) -> MessageType {
        MessageType::AuctionHistory
    }

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        json_bytes(self)
    }
}
