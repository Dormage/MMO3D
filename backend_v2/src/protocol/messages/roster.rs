//! Everyone's combat status on one map, encoded once and shared by all viewers.
//!
//! Nearly every status looks the same to every player, so a crowded map only
//! pays for each one once per frame. The few that depend on the viewer are
//! kept out of the shared bytes and added when that viewer's frame is written.

use std::collections::BTreeMap;
use std::hash::{DefaultHasher, Hash, Hasher};

use crate::game::models::combat::Status;
use crate::protocol::ProtocolError;
use crate::protocol::binary::Writer;

use super::combat_update::write_status;

/// Encoded statuses in id order, exactly as a frame lists them.
#[derive(Debug, Default)]
pub struct StatusBlock {
    /// Every id with the offset where its entry starts.
    starts: Vec<(i64, usize)>,
    bytes: Vec<u8>,
    hash: u64,
}

impl StatusBlock {
    pub fn encode(statuses: &BTreeMap<i64, Status>) -> Result<Self, ProtocolError> {
        let mut writer = Writer::default();
        let mut starts = Vec::with_capacity(statuses.len());
        for (id, status) in statuses {
            starts.push((*id, writer.len()));
            write_entry(&mut writer, *id, status)?;
        }
        let bytes = writer.into_bytes();
        let mut hasher = DefaultHasher::new();
        bytes.hash(&mut hasher);
        Ok(Self {
            starts,
            bytes,
            hash: hasher.finish(),
        })
    }

    /// Write the list for one viewer: the shared statuses, the viewer's `own`
    /// ones at their place in the id order, and the `hostile` heroes marked.
    fn write(
        &self,
        writer: &mut Writer,
        own: &BTreeMap<i64, Status>,
        hostile: &[i64],
    ) -> Result<(), ProtocolError> {
        writer.write_u16_list_len(self.starts.len() + own.len())?;
        // Places where the shared bytes are interrupted. The hostile flag is
        // the last byte of a hero, and `None` stands for setting it.
        let mut changes: Vec<(usize, Option<(i64, &Status)>)> = Vec::new();
        let mut index = 0;
        for id in hostile {
            // Both lists are in id order, so one walk finds them all.
            while self.starts.get(index).is_some_and(|(other, _)| other < id) {
                index += 1;
            }
            if self.starts.get(index).is_some_and(|(other, _)| other == id) {
                changes.push((self.start(index + 1) - 1, None));
            }
        }
        for (id, status) in own {
            let index = self.starts.partition_point(|(other, _)| other < id);
            changes.push((self.start(index), Some((*id, status))));
        }
        changes.sort_by_key(|(at, _)| *at);
        let mut from = 0;
        for (at, change) in changes {
            writer.write_bytes(&self.bytes[from..at]);
            from = at;
            match change {
                Some((id, status)) => write_entry(writer, id, status)?,
                None => {
                    writer.write_u8(1);
                    from += 1;
                }
            }
        }
        writer.write_bytes(&self.bytes[from..]);
        Ok(())
    }

    fn start(&self, index: usize) -> usize {
        self.starts
            .get(index)
            .map_or(self.bytes.len(), |(_, start)| *start)
    }
}

fn write_entry(writer: &mut Writer, id: i64, status: &Status) -> Result<(), ProtocolError> {
    writer.write_i32(id as i32);
    write_status(writer, status)
}

#[derive(Debug, Default)]
pub struct Roster {
    pub heroes: StatusBlock,
    pub monsters: StatusBlock,
    /// Actors that look different to different viewers.
    pub personal: Vec<i64>,
    /// Heroes in open PvP and their party, in id order. Nobody else can be
    /// hostile without a duel.
    pub open: Vec<(i64, Option<u64>)>,
}

/// One viewer's use of the shared roster.
#[derive(Debug, Clone)]
pub struct SharedRoster {
    pub roster: std::sync::Arc<Roster>,
    /// Heroes hostile to this viewer, in id order.
    pub hostile: Vec<i64>,
}

impl SharedRoster {
    pub fn len(&self) -> usize {
        self.roster.heroes.bytes.len() + self.roster.monsters.bytes.len()
    }

    pub fn write(
        &self,
        writer: &mut Writer,
        heroes: &BTreeMap<i64, Status>,
        monsters: &BTreeMap<i64, Status>,
    ) -> Result<(), ProtocolError> {
        self.roster.heroes.write(writer, heroes, &self.hostile)?;
        self.roster.monsters.write(writer, monsters, &[])
    }

    /// A short stand-in for the statuses, used to notice changes.
    pub fn write_signature(&self, writer: &mut Writer) {
        writer.write_u64(self.roster.heroes.hash);
        writer.write_u64(self.roster.monsters.hash);
        for id in &self.hostile {
            writer.write_i64(*id);
        }
    }
}
