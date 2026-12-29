//! Event to handler routing. Nothing calls a handler except this module.

use anyhow::Result;

use crate::events::session::ClientReply;
use crate::events::{CombatEvent, Event, SessionEvent};
use crate::ids::ConnId;
use crate::protocol::MessageType;
use crate::sim::state::Sim;

use self::session::common as session_common;

pub mod abilities;
pub mod admin;
pub mod arena;
pub mod chest;
pub mod combat;
pub mod connection;
pub mod gathering;
pub mod inventory;
pub mod movement;
pub mod quest;
pub mod session;
pub mod social;
pub mod survival;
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
        Event::Session(SessionEvent::ClientHello { .. })
        | Event::Session(SessionEvent::SignOutRequested { .. })
        | Event::Session(SessionEvent::SwitchCharacterRequested { .. })
        | Event::Session(SessionEvent::SessionTicketRequested { .. })
        | Event::Session(SessionEvent::MonsterTiersRequested { .. })
        | Event::Session(SessionEvent::ItemRulesRequested { .. }) => Some(Inbound::Bypass),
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
                SessionEvent::BotLoginRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::BotLogin)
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
                SessionEvent::GuildRequested { conn, sequence, .. } => {
                    (*conn, *sequence, MessageType::GuildRequest)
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
                | SessionEvent::ClientHello { .. }
                | SessionEvent::SignOutRequested { .. }
                | SessionEvent::SwitchCharacterRequested { .. }
                | SessionEvent::SessionTicketRequested { .. }
                | SessionEvent::MonsterTiersRequested { .. }
                | SessionEvent::ItemRulesRequested { .. }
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

/// Run one trigger and recursively run the follow-ups that Java applies inside
/// the same command. Everything else keeps its queue position and is returned.
pub(crate) fn dispatch_immediate<F>(sim: &mut Sim, root: Event, immediate: F) -> Vec<Event>
where
    F: Fn(&Event) -> bool,
{
    use std::collections::VecDeque;

    let mut pending = VecDeque::from([root]);
    let mut queued = Vec::new();
    while let Some(event) = pending.pop_front() {
        let children = match dispatch(sim, event) {
            Ok(children) => children,
            Err(error) => {
                eprintln!("[events] immediate follow-up failed: {error:#}");
                continue;
            }
        };
        let mut now = Vec::new();
        for child in children {
            if immediate(&child) {
                now.push(child);
            } else {
                queued.push(child);
            }
        }
        for child in now.into_iter().rev() {
            pending.push_front(child);
        }
    }
    queued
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
            if let Some(events) = match_gate(sim, conn, sequence, MessageType::ZoneReady) {
                return Some(events);
            }
            defeated_gate(sim, conn, sequence, MessageType::ZoneReady)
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
            if let Some(events) = match_gate(sim, conn, sequence, kind) {
                return Some(events);
            }
            if kind == MessageType::InventoryRequest
                && let Some(id) = sim.sessions.get(&conn).map(|s| s.character_id)
                && crate::game::services::social::reserved(sim, id)
            {
                sim.sessions.get_mut(&conn).unwrap().ack = sequence;
                inventory::common::respond_inventory(
                    sim,
                    id,
                    ClientReply { conn, sequence },
                    "Trade locked",
                );
                return Some(Vec::new());
            }
            defeated_gate(sim, conn, sequence, kind)
        }
    }
}

/// Java checks the defeated hero after chat and before every other post-match
/// packet. The check consumes the packet and updates the acknowledgement; it
/// does not disconnect. Inventory and teleport send their explicit defeat
/// responses here so unsupported packets do not fall through to the final
/// disconnect branch.
fn defeated_gate(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    kind: MessageType,
) -> Option<Vec<Event>> {
    if kind == MessageType::ChatRequest {
        return None;
    }
    let session = sim.sessions.get(&conn)?;
    if !session_common::defeated(sim, session.character_id) {
        return None;
    }
    if kind == MessageType::InventoryRequest {
        if let Some(session) = sim.sessions.get_mut(&conn) {
            let id = session.character_id;
            session.ack = sequence;
            crate::events::handlers::inventory::common::respond_inventory(
                sim,
                id,
                ClientReply { conn, sequence },
                "Defeated",
            );
        }
        return Some(Vec::new());
    }
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if kind == MessageType::TeleportRequest {
        session_common::zone_error(sim, conn, sequence, "Defeated");
    }
    Some(Vec::new())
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
        if let Some(session) = sim.sessions.get_mut(&conn) {
            let id = session.character_id;
            session.ack = sequence;
            crate::events::handlers::inventory::common::respond_inventory(
                sim,
                id,
                ClientReply { conn, sequence },
                "Equipment locked during match.",
            );
        }
    } else if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    Some(Vec::new())
}

fn trigger_connection(event: &Event) -> Option<ConnId> {
    match event {
        Event::Session(SessionEvent::SwitchCharacterRequested { conn, .. })
        | Event::Session(SessionEvent::SignOutRequested { conn, .. })
        | Event::Session(SessionEvent::SessionTicketRequested { conn, .. })
        | Event::Session(SessionEvent::MonsterTiersRequested { conn, .. })
        | Event::Session(SessionEvent::ItemRulesRequested { conn, .. }) => Some(*conn),
        _ => match inbound(event)? {
            Inbound::Bypass => None,
            Inbound::Arena { conn }
            | Inbound::ZoneReady { conn, .. }
            | Inbound::Packet { conn, .. } => Some(conn),
        },
    }
}

pub fn dispatch(sim: &mut Sim, event: Event) -> Result<Vec<Event>> {
    // Java resets the rejection flag on every packet for an existing session,
    // before any transfer, arena-match, defeated, or command gate.
    if let Some(conn) = trigger_connection(&event)
        && let Some(session) = sim.sessions.get_mut(&conn)
    {
        session.rejected = false;
    }
    if let Some(events) = gate(sim, &event) {
        return Ok(events);
    }
    match event {
        Event::Ability(event) => abilities::handle(sim, event),
        Event::Admin(event) => admin::handle(sim, event),
        Event::Arena(event) => arena::handle(sim, event),
        Event::Chest(event) => chest::handle(sim, event),
        Event::Combat(event) => combat::handle(sim, event),
        Event::Connection(event) => connection::handle(sim, event),
        Event::Gathering(event) => gathering::handle(sim, event),
        Event::Inventory(event) => inventory::handle(sim, event),
        Event::Movement(event) => movement::handle(sim, event),
        Event::Quest(event) => quest::handle(sim, event),
        Event::Social(event) => social::handle(sim, event),
        Event::Survival(event) => survival::handle(sim, event),
        Event::Tick(event) => tick::handle(sim, event),
        Event::Session(event) => session::handle(sim, event),
        Event::Scheduled { .. } | Event::Turn { .. } => {
            anyhow::bail!("scheduled wrapper reached dispatch")
        }
    }
}
