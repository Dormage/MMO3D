//! The songs of every map, in playing order, as arranged in the dashboard.
//!
//! `data/music.json` lists the songs in the game and brings the first order.
//! `world-edits/music.json` replaces the order once somebody saves a new one.

use std::collections::{BTreeMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

use anyhow::Context;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

use crate::content::regions;
use crate::game::models::world_edit::WorldEditError;
use crate::ids::uuid_v4;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Entry {
    pub song: String,
    /// Songs that are switched off keep their place in the list.
    pub active: bool,
}

type Playlists = BTreeMap<String, Vec<Entry>>;

#[derive(Deserialize)]
struct Shipped {
    songs: Vec<String>,
    regions: BTreeMap<String, Vec<String>>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct MusicDraft {
    pub revision: String,
    pub regions: Playlists,
}

/// The default has no songs and is never sent, so clients keep their own order.
#[derive(Debug, Default)]
pub struct Music {
    songs: Vec<String>,
    regions: Playlists,
    revision: String,
    version: u64,
    file: PathBuf,
}

impl Music {
    pub fn load(shipped: &Path, edits: &Path) -> anyhow::Result<Self> {
        let text = fs::read_to_string(shipped)
            .with_context(|| format!("reading {}", shipped.display()))?;
        let shipped: Shipped = serde_json::from_str(&text)?;
        let mut lists: Playlists = shipped
            .regions
            .into_iter()
            .map(|(region, songs)| {
                let on = |song| Entry { song, active: true };
                (region, songs.into_iter().map(on).collect())
            })
            .collect();
        let file = edits.join("music.json");
        if file.exists() {
            let text = fs::read_to_string(&file)?;
            let saved: Playlists = serde_json::from_str(&text)
                .with_context(|| format!("reading {}", file.display()))?;
            lists.extend(saved);
            // A later version of the game may have dropped a song.
            for entries in lists.values_mut() {
                entries.retain(|entry| shipped.songs.contains(&entry.song));
            }
        }
        check(&shipped.songs, &lists).map_err(|message| anyhow::anyhow!(message))?;
        Ok(Self {
            songs: shipped.songs,
            regions: lists,
            revision: uuid_v4(),
            version: 1,
            file,
        })
    }

    /// Grows with every save. Zero means there is nothing to send.
    pub fn version(&self) -> u64 {
        self.version
    }

    /// The songs that play on each map. Every map is listed.
    pub fn playing(&self) -> impl ExactSizeIterator<Item = (&'static str, Vec<&str>)> {
        regions::ALL.iter().map(|&region| {
            let entries = self.regions.get(region).map_or(&[][..], Vec::as_slice);
            let songs = entries.iter().filter(|entry| entry.active);
            (region, songs.map(|entry| entry.song.as_str()).collect())
        })
    }

    pub fn editor(&self) -> Value {
        json!({
            "revision": self.revision,
            "songs": self.songs,
            "maps": regions::ALL,
            "regions": self.regions,
        })
    }

    pub fn save(&mut self, draft: MusicDraft) -> Result<(), WorldEditError> {
        if draft.revision != self.revision {
            return Err(WorldEditError::invalid(
                "Somebody else changed the music. Reload before saving.",
            ));
        }
        check(&self.songs, &draft.regions).map_err(WorldEditError::invalid)?;
        if let Some(parent) = self.file.parent() {
            fs::create_dir_all(parent)?;
        }
        let temp = self.file.with_extension(format!("{}.tmp", uuid_v4()));
        fs::write(&temp, json!(draft.regions).to_string())?;
        if let Err(error) = fs::rename(&temp, &self.file) {
            let _ = fs::remove_file(&temp);
            return Err(error.into());
        }
        self.regions = draft.regions;
        self.revision = uuid_v4();
        self.version += 1;
        Ok(())
    }
}

fn check(songs: &[String], lists: &Playlists) -> Result<(), String> {
    for (region, entries) in lists {
        if regions::code(region) == 0 {
            return Err(format!("Unknown map {region}."));
        }
        let mut seen = HashSet::new();
        for entry in entries {
            if !songs.contains(&entry.song) {
                return Err(format!("Unknown song {}.", entry.song));
            }
            if !seen.insert(&entry.song) {
                return Err(format!("{} is twice on one map.", entry.song));
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn shipped() -> PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../data/music.json")
    }

    fn songs(music: &Music, region: &str) -> Vec<String> {
        let (_, songs) = music.playing().find(|(id, _)| *id == region).unwrap();
        songs.into_iter().map(String::from).collect()
    }

    #[test]
    fn shipped_songs_exist() {
        let edits = tempfile::tempdir().unwrap();
        let music = Music::load(&shipped(), edits.path()).unwrap();
        assert_eq!(music.playing().len(), regions::ALL.len());
        let folder = Path::new(env!("CARGO_MANIFEST_DIR")).join("../assets/audio/legacy");
        for song in &music.songs {
            assert!(folder.join(format!("{song}.mp3")).is_file(), "{song}");
        }
    }

    #[test]
    fn saved_order_survives_a_restart() {
        let edits = tempfile::tempdir().unwrap();
        let mut music = Music::load(&shipped(), edits.path()).unwrap();
        let before = songs(&music, "town");
        let mut draft: MusicDraft = serde_json::from_value(music.editor()).unwrap();
        let town = draft.regions.get_mut("town").unwrap();
        town.swap(0, 1);
        town[2].active = false;
        let stale = draft.clone();
        music.save(draft).unwrap();
        assert_eq!(music.version(), 2);

        let again = Music::load(&shipped(), edits.path()).unwrap();
        let after = songs(&again, "town");
        assert_eq!(after[..2], [before[1].clone(), before[0].clone()]);
        assert!(!after.contains(&before[2]));
        assert_eq!(after.len(), before.len() - 1);
        assert_eq!(songs(&again, "pines"), songs(&music, "pines"));
        assert!(music.save(stale).is_err(), "an old page must not win");
    }

    #[test]
    fn refuses_unknown_and_repeated_songs() {
        let edits = tempfile::tempdir().unwrap();
        let mut music = Music::load(&shipped(), edits.path()).unwrap();
        for song in ["../../secret", "sobioor/Caravan of Salt Wind"] {
            let mut draft: MusicDraft = serde_json::from_value(music.editor()).unwrap();
            draft.regions.get_mut("sobioor").unwrap().push(Entry {
                song: song.into(),
                active: true,
            });
            assert!(music.save(draft).is_err(), "{song}");
        }
        assert!(!edits.path().join("music.json").exists());
    }
}
