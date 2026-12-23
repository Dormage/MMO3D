//! `AUCTION_HISTORY`: aggregated fill buckets for one item and window.

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::auction::History;

use super::{NetEncodable, write_binary};

impl NetEncodable for History {
    fn message_type(&self) -> MessageType {
        MessageType::AuctionHistory
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_string(&self.key)?;
            writer.write_i32(self.tier as i32);
            writer.write_i64(self.days);
            writer.write_i64(self.start);
            writer.write_i64(self.step);
            writer.write_u16_list_len(self.points.len())?;
            for point in &self.points {
                writer.write_i64(point.index);
                writer.write_i64(point.units);
                writer.write_i64(point.gold);
            }
            Ok(())
        })
    }
}
