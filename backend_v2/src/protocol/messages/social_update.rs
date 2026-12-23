//! `SOCIAL_UPDATE`: party rosters, trades, invites, and inspect replies.

use std::collections::BTreeMap;

use serde::Serialize;

use crate::game::models::inventory::BagItem;
use crate::game::services::social::Offer;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_json};

#[derive(Debug, Serialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum SocialUpdate<'a> {
    Party {
        members: Vec<String>,
    },
    Trade {
        id: i64,
        name: String,
        version: i64,
        mine: &'a Offer,
        theirs: &'a Offer,
        ready: bool,
        #[serde(rename = "peerReady")]
        peer_ready: bool,
    },
    Closed {
        message: String,
    },
    Invite {
        id: i64,
        name: String,
    },
    Inspect {
        #[serde(skip_serializing_if = "Option::is_none")]
        player: Option<i64>,
        name: String,
        stats: BTreeMap<String, i64>,
        gear: BTreeMap<String, BagItem>,
    },
}

impl NetEncodable for SocialUpdate<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::SocialUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_json(out, self)
    }
}
