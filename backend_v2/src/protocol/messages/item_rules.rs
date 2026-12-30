//! `ITEM_RULES`: items that cannot be destroyed, traded, or sold.
//!
//! Only sent to clients that asked with `ITEM_RULES_REQUEST`. Older clients
//! drop the connection when they receive a message they do not know.

use crate::content::items::ItemCatalog;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

pub struct ItemRules<'a>(pub &'a ItemCatalog);

impl NetEncodable for ItemRules<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::ItemRules
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            let rows = self.0.all_rules();
            writer.write_u16_list_len(rows.len())?;
            for (key, rules) in rows {
                writer.write_string(&key)?;
                writer.write_u8(
                    u8::from(rules.no_destroy)
                        | u8::from(rules.no_trade) << 1
                        | u8::from(rules.no_sell) << 2
                        | u8::from(rules.contraband) << 3,
                );
            }
            Ok(())
        })
    }
}
