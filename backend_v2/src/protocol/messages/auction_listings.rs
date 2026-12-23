//! `AUCTION_LISTINGS`: one page of the open auction book.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug)]
pub struct Listing {
    pub id: i64,
    pub key: String,
    pub tier: i64,
    pub count: i64,
    pub price: i64,
    pub sell: bool,
    pub mine: bool,
    pub crafted_by: Option<String>,
}

#[derive(Debug)]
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
        write_binary(out, |writer| {
            let mut flags = 0u8;
            if self.reset {
                flags |= 1;
            }
            if self.last {
                flags |= 2;
            }
            if self.traded {
                flags |= 4;
            }
            writer.write_u8(flags);
            writer.write_u16_list_len(self.rows.len())?;
            for row in &self.rows {
                writer.write_i64(row.id);
                writer.write_string(&row.key)?;
                writer.write_i32(row.tier as i32);
                writer.write_i32(row.count as i32);
                writer.write_i64(row.price);
                let mut flags = 0u8;
                if row.sell {
                    flags |= 1;
                }
                if row.mine {
                    flags |= 2;
                }
                if row.crafted_by.is_some() {
                    flags |= 4;
                }
                writer.write_u8(flags);
                if let Some(crafted_by) = &row.crafted_by {
                    writer.write_string(crafted_by)?;
                }
            }
            Ok(())
        })
    }
}
