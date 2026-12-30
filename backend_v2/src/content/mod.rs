//! Static game content loaded from the repository.

use std::fmt;
use std::io;
use std::sync::Arc;

pub mod combat;
pub mod drops;
pub mod items;
pub mod monsters;
pub mod quests;
pub mod regions;
pub mod road_portals;
pub mod roster;

/// Shared static content. Gameplay reads it on the simulation thread; the
/// dashboard reads the same handles without crossing the event loop.
pub struct Catalogs {
    pub combat: Arc<combat::CombatCatalog>,
    pub items: Arc<items::ItemCatalog>,
    pub monsters: Arc<monsters::MonsterCatalog>,
    pub quests: Arc<quests::QuestCatalog>,
}

/// Invalid content is a client-visible validation error. JSON and IO failures
/// are server faults. The dashboard maps the two kinds to 400 and 500.
#[derive(Debug)]
pub enum ContentError {
    Invalid(String),
    Json(String),
    Io(io::Error),
}

impl ContentError {
    pub fn invalid<T>(message: impl Into<String>) -> Result<T, Self> {
        Err(Self::Invalid(message.into()))
    }
}

impl fmt::Display for ContentError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Invalid(message) | Self::Json(message) => formatter.write_str(message),
            Self::Io(error) => error.fmt(formatter),
        }
    }
}

impl std::error::Error for ContentError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            Self::Invalid(_) | Self::Json(_) => None,
        }
    }
}

impl From<io::Error> for ContentError {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}

impl From<serde_json::Error> for ContentError {
    fn from(error: serde_json::Error) -> Self {
        Self::Json(error.to_string())
    }
}
