//! `ARENA_UPDATE`: ranked arena lists, invites, match state, and notices.

use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};
use crate::storage::store::{Ranking, SurvivalScore};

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
        /// Both teams, only for clients that asked for team sizes.
        teams: Option<[Vec<ArenaPlayer>; 2]>,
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
    /// Replaces `SurvivalResult` for clients that asked for the statistics.
    SurvivalStats {
        run_id: u64,
        result: u8,
        survival_ms: u32,
        kills: u32,
        damage: u64,
        highest_hit: u32,
        damage_taken: u64,
        /// Place on the leaderboard, or zero.
        place: u8,
    },
    SurvivalRanking {
        rows: Vec<SurvivalScore>,
    },
    /// Only for clients that used the queue requests.
    QueueState {
        queued: bool,
        waiting: u16,
    },
    /// Replaces `QueueState` for clients that asked for team sizes.
    TeamQueue {
        /// Team size of the queue the player is in, or zero.
        size: u8,
        party: bool,
        /// Players waiting for 1v1, 2v2 and 3v3.
        waiting: [u16; 3],
    },
    Ranking {
        size: u8,
        rows: Vec<Ranking>,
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
                    write_players(writer, players)?;
                    writer.write_u16_list_len(matches.len())?;
                    for arena_match in matches {
                        writer.write_i64(arena_match.id);
                        writer.write_string(&arena_match.title)?;
                    }
                    write_ranking(writer, ranking)?;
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
                    teams,
                } => {
                    writer.write_u8(if teams.is_some() { 11 } else { 4 });
                    writer.write_string(title)?;
                    writer.write_u64(*start);
                    writer.write_u64(*end);
                    writer.write_u8(u8::from(*watch));
                    writer.write_i32(*a as i32);
                    writer.write_i32(*b as i32);
                    for team in teams.iter().flatten() {
                        write_players(writer, team)?;
                    }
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
                Self::SurvivalStats {
                    run_id,
                    result,
                    survival_ms,
                    kills,
                    damage,
                    highest_hit,
                    damage_taken,
                    place,
                } => {
                    writer.write_u8(7);
                    writer.write_u64(*run_id);
                    writer.write_u8(*result);
                    writer.write_i32(*survival_ms as i32);
                    writer.write_i32(*kills as i32);
                    writer.write_u64(*damage);
                    writer.write_i32(*highest_hit as i32);
                    writer.write_u64(*damage_taken);
                    writer.write_u8(*place);
                }
                Self::QueueState { queued, waiting } => {
                    writer.write_u8(9);
                    writer.write_u8(u8::from(*queued));
                    writer.write_u16(*waiting);
                }
                Self::TeamQueue {
                    size,
                    party,
                    waiting,
                } => {
                    writer.write_u8(10);
                    writer.write_u8(*size);
                    writer.write_u8(u8::from(*party));
                    for count in waiting {
                        writer.write_u16(*count);
                    }
                }
                Self::Ranking { size, rows } => {
                    writer.write_u8(12);
                    writer.write_u8(*size);
                    write_ranking(writer, rows)?;
                }
                Self::SurvivalRanking { rows } => {
                    writer.write_u8(8);
                    writer.write_u16_list_len(rows.len())?;
                    for row in rows {
                        writer.write_string(&row.name)?;
                        writer.write_i64(row.damage);
                        writer.write_i32(row.survival_ms as i32);
                        writer.write_i32(row.kills as i32);
                        writer.write_u16_list_len(row.gear.len())?;
                        for item in &row.gear {
                            writer.write_string(&item.slot)?;
                            writer.write_string(&item.key)?;
                            writer.write_u8(item.tier as u8);
                        }
                    }
                }
            }
            Ok(())
        })
    }
}

fn write_players(writer: &mut Writer, players: &[ArenaPlayer]) -> Result<(), ProtocolError> {
    writer.write_u16_list_len(players.len())?;
    for player in players {
        writer.write_i32(player.id as i32);
        writer.write_string(&player.name)?;
    }
    Ok(())
}

fn write_ranking(writer: &mut Writer, rows: &[Ranking]) -> Result<(), ProtocolError> {
    writer.write_u16_list_len(rows.len())?;
    for row in rows {
        writer.write_string(&row.name)?;
        writer.write_i64(row.rating);
        writer.write_i64(row.wins);
        writer.write_i64(row.losses);
        writer.write_i64(row.draws);
    }
    Ok(())
}
