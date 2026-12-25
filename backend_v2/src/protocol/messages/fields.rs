//! Binary fields shared by more than one outbound message.

use crate::game::models::inventory::BagItem;
use crate::protocol::ProtocolError;
use crate::protocol::binary::Writer;

pub(super) fn write_item(writer: &mut Writer, item: &BagItem) -> Result<(), ProtocolError> {
    writer.write_i64(item.uid);
    writer.write_string(&item.key)?;
    writer.write_i32(item.tier);
    writer.write_i32(item.count);
    writer.write_i32(item.definition);
    let mut flags = 0u8;
    if item.instance_id.is_some() {
        flags |= 1;
    }
    if item.crafted_by.is_some() {
        flags |= 2;
    }
    writer.write_u8(flags);
    if let Some(instance_id) = &item.instance_id {
        writer.write_string(instance_id)?;
    }
    if let Some(crafted_by) = &item.crafted_by {
        writer.write_string(crafted_by)?;
    }
    Ok(())
}
