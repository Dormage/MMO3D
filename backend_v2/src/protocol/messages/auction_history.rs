//! `AUCTION_HISTORY`: aggregated fill buckets for one item and window.

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::auction::History;

use super::{NetEncodable, write_json};

impl NetEncodable for History {
    fn message_type(&self) -> MessageType {
        MessageType::AuctionHistory
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_json(out, self)
    }
}
