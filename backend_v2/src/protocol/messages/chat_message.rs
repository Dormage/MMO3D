//! `CHAT_MESSAGE`: player chat and system notices.

use serde::Serialize;

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_json};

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
}

#[derive(Serialize)]
struct PlayerMessage<'a> {
    channel: &'a str,
    sender: &'a str,
    id: i64,
    recipient: &'a str,
    text: &'a str,
}

#[derive(Serialize)]
struct NoticeMessage<'a> {
    channel: &'static str,
    text: &'a str,
}

impl NetEncodable for ChatMessage {
    fn message_type(&self) -> MessageType {
        MessageType::ChatMessage
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        match self {
            Self::Player {
                channel,
                sender,
                id,
                recipient,
                text,
            } => write_json(
                out,
                &PlayerMessage {
                    channel,
                    sender,
                    id: *id,
                    recipient,
                    text,
                },
            ),
            Self::Notice { text } => write_json(
                out,
                &NoticeMessage {
                    channel: "system",
                    text,
                },
            ),
        }
    }
}
