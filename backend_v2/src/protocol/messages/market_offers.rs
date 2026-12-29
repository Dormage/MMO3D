//! `MARKET_OFFERS`: what the Black Market pays for every kind of gear right
//! now, sent to players who stand there. Clients before build 15 drop the
//! connection when they receive it.

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::market::Offer;

use super::{NetEncodable, write_binary};

/// The first client that knows this message.
pub const SINCE_BUILD: i32 = 15;

/// The first client that also reads how many more the dealer wants today.
pub const WANTED_SINCE_BUILD: i32 = 19;

#[derive(Debug, Clone)]
pub struct MarketOffers {
    pub offers: Vec<Offer>,
    pub include_wanted: bool,
}

impl NetEncodable for MarketOffers {
    fn message_type(&self) -> MessageType {
        MessageType::MarketOffers
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_u16_list_len(self.offers.len())?;
            for offer in &self.offers {
                writer.write_string(&offer.market_type.key)?;
                writer.write_i32(offer.market_type.tier as i32);
                writer.write_i64(offer.price);
            }
            if self.include_wanted {
                for offer in &self.offers {
                    writer.write_i32(offer.wanted);
                }
            }
            Ok(())
        })
    }
}
