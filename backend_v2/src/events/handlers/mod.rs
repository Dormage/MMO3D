//! Event to handler routing. Nothing calls a handler except this module.

use anyhow::Result;

use crate::events::{CombatEvent, Event, SessionEvent};
use crate::ids::ConnId;
use crate::protocol::MessageType;
use crate::sim::state::Sim;

use self::session::common as session_common;

pub mod abilities;
pub mod admin;
pub mod arena;
pub mod combat;
pub mod connection;
pub mod gathering;
pub mod inventory;
pub mod movement;
pub mod quest;
pub mod session;
pub mod social;
pub mod tick;

enum Inbound {
    Bypass,
    Arena {
        conn: ConnId,
    },
    ZoneReady {
        conn: ConnId,
        sequence: u16,
        region: u8,
    },
    Packet {
        conn: ConnId,
        sequence: u16,
        kind: MessageType,
    },
}

fn inbound(event: &Event) -> Option<Inbound> {
    match event {
        Event::Session(SessionEvent::SignOutRequested { .. })
        | Event::Session(SessionEvent::SessionTicketRequested { .. }) => Some(Inbound::Bypass),
        Event::Session(SessionEvent::ArenaRequested { conn, .. }) => {
            Some(Inbound::Arena { conn: *conn })
        }
        Event::Session(SessionEvent::ZoneReady {
            conn,
            sequence,
            region,
        }) => Some(Inbound::ZoneReady {
            conn: *conn,
            sequence: *sequence,
            region: *region,
        }),
        Event::Session(event) => {
            let (conn, sequence, kind) = match event {
                SessionEvent::LoginRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::LoginRequest)
                }
                SessionEvent::RegisterRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::RegisterRequest)
                }
                SessionEvent::CreateCharacterRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::CreateCharacter)
                }
                SessionEvent::EnterWorldRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::EnterWorldRequest)
                }
                SessionEvent::ResumeRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::Resume)
                }
                SessionEvent::TerrainClickRequested { conn, sequence, .. }
                | SessionEvent::MoveRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::MoveToRequest)
                }
                SessionEvent::StopRequested { conn, sequence } => {
                    (*conn, *sequence, MessageType::StopRequest)
                }
                SessionEvent::ChatRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::ChatRequest)
                }
                SessionEvent::InventoryRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::InventoryRequest)
                }
                SessionEvent::AuctionHistoryRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::AuctionHistoryRequest)
                }
                SessionEvent::TeleportRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::TeleportRequest)
                }
                SessionEvent::OpenNpcRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::OpenNpcRequest)
                }
                SessionEvent::QuestAcceptRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::QuestAcceptRequest)
                }
                SessionEvent::QuestCompleteRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::QuestCompleteRequest)
                }
                SessionEvent::SocialRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::SocialRequest)
                }
                SessionEvent::GatherResourceRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::GatherResourceRequest)
                }
                SessionEvent::InvalidPacket {
                    conn,
                    sequence,
                    message_type,
                }
                | SessionEvent::UnhandledPacket {
                    conn,
                    sequence,
                    message_type,
                    ..
                } => (*conn, *sequence, *message_type),
                SessionEvent::Entered { .. }
                | SessionEvent::Tick { .. }
                | SessionEvent::RegisterHashed { .. }
                | SessionEvent::LoginChecked { .. }
                | SessionEvent::SignOutRequested { .. }
                | SessionEvent::SessionTicketRequested { .. }
                | SessionEvent::ZoneReady { .. }
                | SessionEvent::ArenaRequested { .. } => return None,
            };
            Some(Inbound::Packet {
                conn,
                sequence,
                kind,
            })
        }
        Event::Combat(CombatEvent::AttackTargetRequested { conn, sequence, .. }) => {
            Some(Inbound::Packet {
                conn: *conn,
                sequence: *sequence,
                kind: MessageType::AttackTargetRequest,
            })
        }
        Event::Combat(CombatEvent::TargetEntityRequested { conn, sequence, .. }) => {
            Some(Inbound::Packet {
                conn: *conn,
                sequence: *sequence,
                kind: MessageType::TargetEntityRequest,
            })
        }
        Event::Combat(CombatEvent::UseGearSkillRequested { conn, sequence, .. }) => {
            Some(Inbound::Packet {
                conn: *conn,
                sequence: *sequence,
                kind: MessageType::UseGearSkillRequest,
            })
        }
        Event::Combat(CombatEvent::DuelRequested { conn, sequence, .. }) => Some(Inbound::Packet {
            conn: *conn,
            sequence: *sequence,
            kind: MessageType::DuelRequest,
        }),
        Event::Combat(CombatEvent::DuelResponded { conn, sequence, .. }) => Some(Inbound::Packet {
            conn: *conn,
            sequence: *sequence,
            kind: MessageType::DuelResponse,
        }),
        _ => None,
    }
}

fn match_allows(kind: MessageType) -> bool {
    matches!(
        kind,
        MessageType::MoveToRequest
            | MessageType::StopRequest
            | MessageType::TargetEntityRequest
            | MessageType::AttackTargetRequest
            | MessageType::UseGearSkillRequest
            | MessageType::ChatRequest
    )
}

/// Java's per-packet transfer and arena-match gates. Returns `Some` when the
/// packet must stop here.
fn gate(sim: &mut Sim, event: &Event) -> Option<Vec<Event>> {
    let inbound = inbound(event)?;
    match inbound {
        Inbound::Bypass => None,
        Inbound::Arena { conn } => {
            if sim
                .sessions
                .get(&conn)
                .is_some_and(|session| session.transferring)
            {
                return Some(Vec::new());
            }
            None
        }
        Inbound::ZoneReady {
            conn,
            sequence,
            region,
        } => {
            let session = sim.sessions.get_mut(&conn)?;
            if session.transferring {
                if crate::content::regions::code(&session.region) == region {
                    session.transferring = false;
                    session.ack = sequence;
                }
                return Some(Vec::new());
            }
            match_gate(sim, conn, sequence, MessageType::ZoneReady)
        }
        Inbound::Packet {
            conn,
            sequence,
            kind,
        } => {
            let session = sim.sessions.get(&conn);
            if session.is_some_and(|session| session.transferring) {
                return Some(Vec::new());
            }
            match_gate(sim, conn, sequence, kind)
        }
    }
}

fn match_gate(sim: &mut Sim, conn: ConnId, sequence: u16, kind: MessageType) -> Option<Vec<Event>> {
    let session = sim.sessions.get(&conn)?;
    let Some(match_id) = session.match_id else {
        return None;
    };
    let viewing = session.viewing;
    let now = sim.tick;
    let locked = viewing
        || sim
            .arena
            .matches
            .get(&match_id)
            .is_none_or(|arena| arena.exit != 0 || now < arena.start)
        || !match_allows(kind);
    if !locked {
        return None;
    }
    if kind == MessageType::InventoryRequest && !viewing {
        let Some((key, mut session)) = sim.sessions.remove_entry(&conn) else {
            return Some(Vec::new());
        };
        session.ack = sequence;
        session_common::send_inventory(sim, &mut session, "Equipment locked during match.");
        sim.sessions.insert(key, session);
    } else if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    Some(Vec::new())
}

pub fn dispatch(sim: &mut Sim, event: Event) -> Result<Vec<Event>> {
    if let Some(events) = gate(sim, &event) {
        return Ok(events);
    }
    match event {
        Event::Ability(event) => abilities::handle(sim, event),
        Event::Admin(event) => admin::handle(sim, event),
        Event::Arena(event) => arena::handle(sim, event),
        Event::Combat(event) => combat::handle(sim, event),
        Event::Connection(event) => connection::handle(sim, event),
        Event::Gathering(event) => gathering::handle(sim, event),
        Event::Inventory(event) => inventory::handle(sim, event),
        Event::Movement(event) => movement::handle(sim, event),
        Event::Quest(event) => quest::handle(sim, event),
        Event::Social(event) => social::handle(sim, event),
        Event::Tick(event) => tick::handle(sim, event),
        Event::Session(event) => session::handle(sim, event),
        Event::Scheduled { .. } => anyhow::bail!("scheduled wrapper reached dispatch"),
    }
}
