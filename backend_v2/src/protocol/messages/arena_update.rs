//! `ARENA_UPDATE`: ranked arena lists, invites, match state, and notices.

use crate::protocol::{MessageType, ProtocolError};
use crate::storage::store::Ranking;

use super::{NetEncodable, write_binary};

#[derive(Debug)]
pub struct ArenaPlayer {
    pub id: i64,
    pub name: String,
}

#[derive(Debug)]
pub struct ArenaMatchView {
    pub id: i64,
    pub title: String,
}

#[derive(Debug)]
pub enum ArenaUpdate {
    Invite {
        id: i64,
        name: String,
        until: u64,
    },
    List {
        players: Vec<ArenaPlayer>,
        matches: Vec<ArenaMatchView>,
        ranking: Vec<Ranking>,
    },
    Expired {
        id: i64,
    },
    Return {
        text: String,
    },
    Enter {
        title: String,
        start: u64,
        end: u64,
        watch: bool,
        a: i64,
        b: i64,
    },
    Notice {
        text: String,
    },
    SurvivalResult {
        run_id: u64,
        result: u8,
        survival_ms: u32,
        kills: u32,
        damage: u64,
    },
}

impl NetEncodable for ArenaUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::ArenaUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            match self {
                Self::Invite { id, name, until } => {
                    writer.write_u8(0);
                    writer.write_i32(*id as i32);
                    writer.write_string(name)?;
                    writer.write_u64(*until);
                }
                Self::List {
                    players,
                    matches,
                    ranking,
                } => {
                    writer.write_u8(1);
                    writer.write_u16_list_len(players.len())?;
                    for player in players {
                        writer.write_i32(player.id as i32);
                        writer.write_string(&player.name)?;
                    }
                    writer.write_u16_list_len(matches.len())?;
                    for arena_match in matches {
                        writer.write_i64(arena_match.id);
                        writer.write_string(&arena_match.title)?;
                    }
                    writer.write_u16_list_len(ranking.len())?;
                    for row in ranking {
                        writer.write_string(&row.name)?;
                        writer.write_i64(row.rating);
                        writer.write_i64(row.wins);
                        writer.write_i64(row.losses);
                        writer.write_i64(row.draws);
                    }
                }
                Self::Expired { id } => {
                    writer.write_u8(2);
                    writer.write_i32(*id as i32);
                }
                Self::Return { text } => {
                    writer.write_u8(3);
                    writer.write_string(text)?;
                }
                Self::Enter {
                    title,
                    start,
                    end,
                    watch,
                    a,
                    b,
                } => {
                    writer.write_u8(4);
                    writer.write_string(title)?;
                    writer.write_u64(*start);
                    writer.write_u64(*end);
                    writer.write_u8(u8::from(*watch));
                    writer.write_i32(*a as i32);
                    writer.write_i32(*b as i32);
                }
                Self::Notice { text } => {
                    writer.write_u8(5);
                    writer.write_string(text)?;
                }
                Self::SurvivalResult {
                    run_id,
                    result,
                    survival_ms,
                    kills,
                    damage,
                } => {
                    writer.write_u8(6);
                    writer.write_u64(*run_id);
                    writer.write_u8(*result);
                    writer.write_i32(*survival_ms as i32);
                    writer.write_i32(*kills as i32);
                    writer.write_u64(*damage);
                }
            }
            Ok(())
        })
    }
}
