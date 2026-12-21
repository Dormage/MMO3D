//! Regional combat state.
//!
//! The world owns actors. An encounter groups the actors that share a duel,
//! arena run, or boss fight and keeps the rules that belong to that group.

use std::collections::BTreeMap;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CombatMode {
    Open,
    Duel,
    Arena,
    DragonRaid,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DuelState {
    pub challenger: i64,
    pub target: i64,
    pub accepted: bool,
    pub end_tick: u64,
}

#[derive(Debug, Clone)]
pub struct Encounter {
    pub id: String,
    pub region: String,
    pub mode: CombatMode,
    pub members: Vec<i64>,
    pub duel: Option<DuelState>,
    pub arena_end_tick: u64,
    pub active: bool,
    pub values: BTreeMap<String, i64>,
}

impl Encounter {
    pub fn new(id: impl Into<String>, region: impl Into<String>, mode: CombatMode) -> Self {
        Self {
            id: id.into(),
            region: region.into(),
            mode,
            members: Vec::new(),
            duel: None,
            arena_end_tick: 0,
            active: false,
            values: BTreeMap::new(),
        }
    }

    pub fn contains(&self, actor: i64) -> bool {
        self.members.contains(&actor)
    }
}
