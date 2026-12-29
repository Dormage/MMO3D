//! `CHAT_MESSAGE`: player chat and system notices.

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone)]
pub enum ChatMessage {
    Player {
        channel: String,
        sender: String,
        id: i64,
        recipient: String,
        text: String,
    },
    Notice {
        text: String,
    },
    /// A player message with the guild tag of its sender.
    Tagged {
        tag: String,
        message: Box<ChatMessage>,
    },
}

impl NetEncodable for ChatMessage {
    fn message_type(&self) -> MessageType {
        MessageType::ChatMessage
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        if let Self::Tagged { tag, message } = self {
            write_binary(out, |writer| {
                writer.write_u8(2);
                writer.write_string(tag)
            })?;
            return message.write_payload(out);
        }
        write_binary(out, |writer| match self {
            Self::Player {
                channel,
                sender,
                id,
                recipient,
                text,
            } => {
                writer.write_u8(0);
                writer.write_string(channel)?;
                writer.write_string(sender)?;
                writer.write_i32(*id as i32);
                writer.write_string(recipient)?;
                writer.write_string(text)
            }
            Self::Notice { text } => {
                writer.write_u8(1);
                writer.write_string(text)
            }
            Self::Tagged { .. } => Ok(()),
        })
    }
}
