//! Turns a decoded client packet into the root event handled by the loop.
//!
//! Parsing is pure and may run on the network task. Every message type that
//! has been ported gets its own event; unported types stay on the explicit
//! `UnhandledPacket` path so they remain visible in logs and metrics.

use crate::events::combat::CombatEvent;
use crate::events::event::Event;
use crate::events::session::SessionEvent;
use crate::game::models::nav::Point;
use crate::game::models::position::WorldPosition;
use crate::ids::ConnId;
use crate::protocol::binary::Reader;
use crate::protocol::message_type::MessageType;
use crate::protocol::packet::Packet;

pub(crate) fn from_client_packet(conn: ConnId, packet: Packet) -> Event {
    let sequence = packet.sequence;
    let invalid = || {
        Event::Session(SessionEvent::InvalidPacket {
            conn,
            sequence,
            message_type: packet.message_type,
        })
    };
    let mut reader = Reader::new(&packet.payload);
    let event = match packet.message_type {
        MessageType::LoginRequest => {
            let username = match reader.read_string() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let password = match reader.read_string() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            if !reader.is_empty() {
                return invalid();
            }
            SessionEvent::LoginRequested {
                conn,
                sequence,
                username,
                password,
            }
        }
        // Later clients may add fields, so extra bytes are fine here.
        MessageType::ClientHello => {
            let Ok(build) = reader.read_i32() else {
                return invalid();
            };
            SessionEvent::ClientHello { conn, build }
        }
        MessageType::BotLogin => {
            let (Ok(key), Ok(username), Ok(look)) = (
                reader.read_string(),
                reader.read_string(),
                reader.read_i32(),
            ) else {
                return invalid();
            };
            if !reader.is_empty() {
                return invalid();
            }
            SessionEvent::BotLoginRequested {
                conn,
                sequence,
                key,
                username,
                look,
            }
        }
        MessageType::RegisterRequest => {
            let username = match reader.read_string() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let password = match reader.read_string() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let creator = if reader.remaining() == 1 {
                match reader.read_u8() {
                    Ok(1) => true,
                    _ => return invalid(),
                }
            } else if !reader.is_empty() {
                return invalid();
            } else {
                false
            };
            SessionEvent::RegisterRequested {
                conn,
                sequence,
                username,
                password,
                creator,
            }
        }
        MessageType::CreateCharacter => {
            let name = match reader.read_string() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let region = match reader.read_u8() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let (look, trailing) = match reader.remaining() {
                0 => (0, false),
                4 => match reader.read_i32() {
                    Ok(value) => (value, false),
                    Err(_) => return invalid(),
                },
                _ => (0, true),
            };
            SessionEvent::CreateCharacterRequested {
                conn,
                sequence,
                name,
                region,
                look,
                trailing,
            }
        }
        MessageType::EnterWorldRequest => {
            if reader.remaining() != 4 {
                return invalid();
            }
            let character_id = match reader.read_i32() {
                Ok(value) => i64::from(value),
                Err(_) => return invalid(),
            };
            SessionEvent::EnterWorldRequested {
                conn,
                sequence,
                character_id,
            }
        }
        MessageType::SessionTicket => {
            if !reader.is_empty() {
                return invalid();
            }
            SessionEvent::SessionTicketRequested { conn, sequence }
        }
        MessageType::MonsterTiersRequest => {
            if !reader.is_empty() {
                return invalid();
            }
            SessionEvent::MonsterTiersRequested { conn, sequence }
        }
        MessageType::ItemRulesRequest => {
            if !reader.is_empty() {
                return invalid();
            }
            SessionEvent::ItemRulesRequested { conn, sequence }
        }
        MessageType::Resume => {
            if reader.remaining() != 32 {
                return invalid();
            }
            let ticket = match reader.read_bytes(32) {
                Ok(bytes) => bytes.to_vec(),
                Err(_) => return invalid(),
            };
            SessionEvent::ResumeRequested {
                conn,
                sequence,
                ticket,
            }
        }
        MessageType::MoveToRequest => match reader.remaining() {
            12 => {
                let x = match reader.read_i32() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                let y = match reader.read_i32() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                let height = match reader.read_i32() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                SessionEvent::TerrainClickRequested {
                    conn,
                    sequence,
                    point: Point::new(x, y, height),
                }
            }
            8 => {
                let x = match reader.read_i32() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                let y = match reader.read_i32() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                SessionEvent::MoveRequested {
                    conn,
                    sequence,
                    destination: WorldPosition::new(x, y),
                }
            }
            _ => return invalid(),
        },
        MessageType::StopRequest => {
            if !reader.is_empty() {
                return invalid();
            }
            SessionEvent::StopRequested { conn, sequence }
        }
        MessageType::TeleportRequest => {
            let (origin, destination) = if reader.remaining() == 2 {
                let origin = match reader.read_u8() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                let destination = match reader.read_u8() {
                    Ok(value) => value,
                    Err(_) => return invalid(),
                };
                (Some(origin), Some(destination))
            } else {
                (None, None)
            };
            SessionEvent::TeleportRequested {
                conn,
                sequence,
                origin,
                destination,
            }
        }
        MessageType::AttackTargetRequest => {
            if reader.remaining() != 4 {
                return invalid();
            }
            let target = match reader.read_i32() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            return Event::Combat(CombatEvent::AttackTargetRequested {
                conn,
                sequence,
                target,
            });
        }
        MessageType::TargetEntityRequest => {
            if reader.remaining() != 4 {
                return invalid();
            }
            let target = match reader.read_i32() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            return Event::Combat(CombatEvent::TargetEntityRequested {
                conn,
                sequence,
                target,
            });
        }
        MessageType::UseGearSkillRequest => {
            if reader.remaining() != 5 && reader.remaining() != 9 {
                return invalid();
            }
            let slot = match reader.read_u8() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let dx = match reader.read_u16() {
                Ok(value) => value as i16,
                Err(_) => return invalid(),
            };
            let dz = match reader.read_u16() {
                Ok(value) => value as i16,
                Err(_) => return invalid(),
            };
            let target = if reader.remaining() == 4 {
                match reader.read_i32() {
                    Ok(value) => Some(value),
                    Err(_) => return invalid(),
                }
            } else {
                None
            };
            return Event::Combat(CombatEvent::UseGearSkillRequested {
                conn,
                sequence,
                slot,
                dx,
                dz,
                target,
            });
        }
        MessageType::DuelRequest => {
            if reader.remaining() != 4 {
                return invalid();
            }
            let target = match reader.read_i32() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            return Event::Combat(CombatEvent::DuelRequested {
                conn,
                sequence,
                target,
            });
        }
        MessageType::DuelResponse => {
            if reader.remaining() != 5 {
                return invalid();
            }
            let target = match reader.read_i32() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            let accept = match reader.read_u8() {
                Ok(value) => value == 1,
                Err(_) => return invalid(),
            };
            return Event::Combat(CombatEvent::DuelResponded {
                conn,
                sequence,
                target,
                accept,
            });
        }
        MessageType::ChatRequest => SessionEvent::ChatRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::InventoryRequest => SessionEvent::InventoryRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::AuctionHistoryRequest => SessionEvent::AuctionHistoryRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::ArenaRequest => SessionEvent::ArenaRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::OpenNpcRequest => SessionEvent::OpenNpcRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::QuestAcceptRequest => SessionEvent::QuestAcceptRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::QuestCompleteRequest => SessionEvent::QuestCompleteRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::SocialRequest => SessionEvent::SocialRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::GuildRequest => SessionEvent::GuildRequested {
            conn,
            sequence,
            payload: packet.payload.clone(),
        },
        MessageType::GatherResourceRequest => {
            if reader.remaining() != 4 {
                return invalid();
            }
            let resource = match reader.read_i32() {
                Ok(value) => i64::from(value),
                Err(_) => return invalid(),
            };
            SessionEvent::GatherResourceRequested {
                conn,
                sequence,
                resource,
            }
        }
        MessageType::SwitchCharacter if reader.remaining() == 0 => {
            SessionEvent::SwitchCharacterRequested { conn, sequence }
        }
        MessageType::SignOut => SessionEvent::SignOutRequested { conn },
        MessageType::ZoneReady => {
            if reader.remaining() != 1 {
                return invalid();
            }
            let region = match reader.read_u8() {
                Ok(value) => value,
                Err(_) => return invalid(),
            };
            SessionEvent::ZoneReady {
                conn,
                sequence,
                region,
            }
        }
        _ => SessionEvent::UnhandledPacket {
            conn,
            sequence,
            message_type: packet.message_type,
            payload: packet.payload.clone(),
        },
    };
    Event::Session(event)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::MessageType;

    #[test]
    fn teleport_request_reads_origin_then_destination() {
        let packet = Packet::new(7, MessageType::TeleportRequest, vec![1, 2]).unwrap();
        match from_client_packet(crate::ids::ConnId(1), packet) {
            Event::Session(crate::events::SessionEvent::TeleportRequested {
                sequence,
                origin,
                destination,
                ..
            }) => {
                assert_eq!(sequence, 7);
                assert_eq!(origin, Some(1));
                assert_eq!(destination, Some(2));
            }
            _ => panic!("dependency"),
        }
        let malformed = Packet::new(8, MessageType::TeleportRequest, vec![2]).unwrap();
        match from_client_packet(crate::ids::ConnId(1), malformed) {
            Event::Session(crate::events::SessionEvent::TeleportRequested {
                origin,
                destination,
                ..
            }) => {
                assert_eq!(origin, None);
                assert_eq!(destination, None);
            }
            _ => panic!("dependency"),
        }
    }
}
