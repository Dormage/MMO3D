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
    let guild = from.guild.as_ref().map(|badge| badge.guild);
    if channel == "guild" && guild.is_none() {
        notice(sim, conn, sequence, "Join a guild first.");
        return Ok(Vec::new());
    }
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
        || text.chars().any(crate::protocol::requests::forbidden_character)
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
                && (channel != "guild"
                    || (peer.guilds && peer.guild.as_ref().map(|badge| badge.guild) == guild))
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
    // Older clients do not know the message with a guild tag.
    let tagged = from.guild.map(|badge| ChatMessage::Tagged {
        tag: badge.tag,
        message: Box::new(message.clone()),
    });
    let encoded = message.encoded_payload().and_then(|plain| {
        let tagged = tagged.map(|message| message.encoded_payload()).transpose()?;
        Ok((tagged.unwrap_or_else(|| plain.clone()), plain))
    });
    let (tagged, plain) = match encoded {
        Ok(payloads) => payloads,
        Err(error) => {
            eprintln!("[chat] encoding message for character {id}: {error}");
            return Ok(Vec::new());
        }
    };
    for peer in peers {
        let payload = if peer.guilds { &tagged } else { &plain };
        sim.send_payload(peer.conn, peer.ack, payload);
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
