use anyhow::Result;

use crate::events::Event;
use crate::game::models::session::DEFAULT_CHANNELS;
use crate::ids::ConnId;
use crate::protocol::NetEncodable;
use crate::protocol::messages::chat_message::ChatMessage;
use crate::sim::state::Sim;
use crate::storage::store::{ChatEntry, valid_name};

use super::common;

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    payload: &[u8],
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if sim
        .sessions
        .get(&conn)
        .is_some_and(|session| session.expires != 0)
    {
        return Ok(Vec::new());
    }
    if payload.len() > crate::protocol::requests::MAX_CHAT_BYTES + 2 {
        notice(sim, conn, sequence, "Message too long.");
        return Ok(Vec::new());
    }
    let Some(line) = crate::protocol::requests::chat(payload) else {
        notice(sim, conn, sequence, "Invalid request.");
        return Ok(Vec::new());
    };
    let line = line.trim();
    let (channel_text, text) = split_spaces(line);
    let mut channel = channel_text.to_lowercase();
    let mut text = text.to_string();
    if channel == "global" {
        channel = "world".to_string();
    }
    if matches!(channel.as_str(), "join" | "leave") && DEFAULT_CHANNELS.contains(&text.as_str()) {
        let Some(session) = sim.sessions.get_mut(&conn) else {
            return Ok(Vec::new());
        };
        if channel == "join" {
            session.channels.insert(text.clone());
            notice(sim, conn, sequence, &format!("{text} enabled."));
        } else {
            session.channels.remove(&text);
            notice(sim, conn, sequence, &format!("{text} muted."));
        }
        return Ok(Vec::new());
    }
    if channel == "wisper" {
        channel = "whisper".to_string();
    }
    let allowed = DEFAULT_CHANNELS.contains(&channel.as_str());
    let member = sim
        .sessions
        .get(&conn)
        .is_some_and(|session| session.channels.contains(&channel));
    if !allowed || !member {
        notice(sim, conn, sequence, "Unknown or muted channel.");
        return Ok(Vec::new());
    }
    let party = crate::game::services::social::party_of(sim, id);
    if channel == "party" && party.is_none() {
        notice(sim, conn, sequence, "Join a party first.");
        return Ok(Vec::new());
    }
    let Some(from) = sim.sessions.get(&conn).cloned() else {
        return Ok(Vec::new());
    };
    let mut recipient = None;
    let mut recipient_conn = None;
    if channel == "whisper" {
        let (name, message) = split_spaces(&text);
        let name = name.strip_prefix('@').unwrap_or(name);
        if message.is_empty() || !valid_name(name) {
            notice_sim(sim, conn, sequence, "Use /whisper @username message");
            return Ok(Vec::new());
        }
        let by_account = text.starts_with('@');
        let found: Vec<&crate::game::models::session::Session> = sim
            .sessions
            .values()
            .filter(|peer| {
                peer.expires == 0
                    && !peer.transferring
                    && peer.channels.contains("whisper")
                    && if by_account {
                        peer.username.eq_ignore_ascii_case(name)
                    } else {
                        peer.character_name.eq_ignore_ascii_case(name)
                    }
            })
            .collect();
        if found.len() > 1 {
            notice_sim(sim, conn, sequence, "Ambiguous name. Use @username.");
            return Ok(Vec::new());
        }
        let Some(peer) = found.first() else {
            notice_sim(sim, conn, sequence, "Whisper recipient unavailable.");
            return Ok(Vec::new());
        };
        recipient = Some(peer.username.clone());
        recipient_conn = Some(peer.conn);
        text = message.to_string();
    }
    if text.trim().is_empty()
        || text.chars().count() > 240
        || text.chars().any(forbidden_chat_character)
    {
        notice_sim(sim, conn, sequence, "Enter 1–240 characters on one line.");
        return Ok(Vec::new());
    }
    let entry = ChatEntry {
        account: from.account_id,
        character: id,
        sender: &from.username,
        region: &from.region,
        channel: &channel,
        recipient: recipient.as_deref(),
        message: &text,
        now: sim.now_ms,
    };
    match sim.store.record_chat(&entry) {
        Ok(remaining) if remaining > 0 => {
            notice_sim(
                sim,
                conn,
                sequence,
                &format!(
                    "Wait {}s before posting in {channel}.",
                    (remaining + 999) / 1000
                ),
            );
            return Ok(Vec::new());
        }
        Ok(_) => {}
        Err(error) => {
            eprintln!("[chat] saving message for character {id}: {error:#}");
            notice_sim(sim, conn, sequence, "Chat unavailable. Message not sent.");
            return Ok(Vec::new());
        }
    }
    let peers: Vec<_> = sim
        .sessions
        .values()
        .filter(|peer| {
            !peer.transferring
                && peer.expires == 0
                && peer.channels.contains(&channel)
                && (channel != "local" || peer.region == from.region)
                && (channel != "party"
                    || crate::game::services::social::party_of(sim, peer.character_id) == party)
                && (recipient_conn.is_none()
                    || peer.conn == conn
                    || Some(peer.conn) == recipient_conn)
        })
        .cloned()
        .collect();
    let message = ChatMessage::Player {
        channel,
        sender: from.username,
        id,
        recipient: recipient.unwrap_or_default(),
        text,
    };
    let payload = match message.encoded_payload() {
        Ok(payload) => payload,
        Err(error) => {
            eprintln!("[chat] encoding message for character {id}: {error}");
            return Ok(Vec::new());
        }
    };
    for peer in peers {
        sim.send_payload(peer.conn, peer.ack, &payload);
    }
    Ok(Vec::new())
}

fn notice(sim: &mut Sim, conn: ConnId, sequence: u16, text: &str) {
    notice_sim(sim, conn, sequence, text);
}

fn notice_sim(sim: &Sim, conn: ConnId, sequence: u16, text: &str) {
    let message = ChatMessage::Notice {
        text: text.to_string(),
    };
    sim.send(conn, sequence, &message);
}

/// Split on the first run of ASCII spaces, matching Java `split(" +", 2)`.
fn split_spaces(text: &str) -> (&str, &str) {
    match text.find(' ') {
        Some(index) => {
            let rest = text[index..].trim_start_matches(' ');
            (&text[..index], rest)
        }
        None => (text, ""),
    }
}

fn forbidden_chat_character(character: char) -> bool {
    character.is_control()
        || matches!(character, '\u{2028}' | '\u{2029}' | '\u{fffd}')
        || matches!(
            character,
            '\u{00ad}'
                | '\u{0600}'..='\u{0605}'
                | '\u{061c}'
                | '\u{06dd}'
                | '\u{070f}'
                | '\u{0890}'..='\u{0891}'
                | '\u{08e2}'
                | '\u{180e}'
                | '\u{200b}'..='\u{200f}'
                | '\u{202a}'..='\u{202e}'
                | '\u{2060}'..='\u{2064}'
                | '\u{2066}'..='\u{206f}'
                | '\u{feff}'
                | '\u{fff9}'..='\u{fffb}'
                | '\u{110bd}'
                | '\u{110cd}'
                | '\u{13430}'..='\u{1343f}'
                | '\u{1bca0}'..='\u{1bca3}'
                | '\u{1d173}'..='\u{1d17a}'
                | '\u{e0001}'
                | '\u{e0020}'..='\u{e007f}'
        )
}
