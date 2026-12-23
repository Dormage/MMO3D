//! `LOGIN_RESPONSE`: lobby authentication result.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone)]
pub struct LoginResponse {
    pub success: bool,
    pub message: String,
    pub tick: u64,
}

impl NetEncodable for LoginResponse {
    fn message_type(&self) -> MessageType {
        MessageType::LoginResponse
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_u8(u8::from(self.success));
            writer.write_string(&self.message)?;
            writer.write_u64(self.tick);
            Ok(())
        })
    }
}
