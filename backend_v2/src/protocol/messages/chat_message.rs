//! `CHAT_MESSAGE`: player chat and system notices.

use serde::Serialize;

use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, json_bytes};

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

    fn payload(&self) -> Result<Vec<u8>, ProtocolError> {
        match self {
            Self::Player {
                channel,
                sender,
                id,
                recipient,
                text,
            } => json_bytes(&PlayerMessage {
                channel,
                sender,
                id: *id,
                recipient,
                text,
            }),
            Self::Notice { text } => json_bytes(&NoticeMessage {
                channel: "system",
                text,
            }),
        }
    }
}
