//! `LOGIN_RESPONSE`: lobby authentication result.

use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};

use super::NetEncodable;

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

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        let mut writer = Writer::new();
        writer.write_u8(u8::from(self.success));
        writer.write_string(&self.message)?;
        writer.write_u64(self.tick);
        Ok(writer.into_bytes())
    }
}
