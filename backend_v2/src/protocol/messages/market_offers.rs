//! `MARKET_OFFERS`: what the Black Market pays for every kind of gear right
//! now, sent to players who stand there. Clients before build 15 drop the
//! connection when they receive it.

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::market::MarketType;

use super::{NetEncodable, write_binary};

/// The first client that knows this message.
pub const SINCE_BUILD: i32 = 15;

#[derive(Debug, Clone)]
pub struct MarketOffers(pub Vec<(MarketType, i64)>);

impl NetEncodable for MarketOffers {
    fn message_type(&self) -> MessageType {
        MessageType::MarketOffers
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_u16_list_len(self.0.len())?;
            for (gear, price) in &self.0 {
                writer.write_string(&gear.key)?;
                writer.write_i32(gear.tier as i32);
                writer.write_i64(*price);
            }
            Ok(())
        })
    }
}
