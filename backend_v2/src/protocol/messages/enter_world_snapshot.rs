//! `ENTER_WORLD_SNAPSHOT` and `ENTITY_POSITION_CORRECTION`: the local hero,
//! the rejected flag, and all peers visible in the current region.
//!
//! The join frame uses `ENTER_WORLD_SNAPSHOT`. Later five-tick movement frames
//! reuse the same payload under `ENTITY_POSITION_CORRECTION`.

use crate::game::services::world::Snapshot;
use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Default)]
pub struct SnapshotPeers {
    count: usize,
    data: Writer,
}

impl SnapshotPeers {
    pub fn push(&mut self, peer: &Snapshot) {
        write_peer(&mut self.data, peer);
        self.count += 1;
    }

    fn count(&self) -> usize {
        self.count
    }
}

#[derive(Debug, Clone, Copy)]
pub struct EnterWorldSnapshot<'a> {
    pub tick: u64,
    pub character_id: i64,
    pub rejected: bool,
    pub peers: Option<&'a SnapshotPeers>,
    pub viewer: Option<&'a Snapshot>,
}

impl NetEncodable for EnterWorldSnapshot<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::EnterWorldSnapshot
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        let peer_count =
            self.peers.map_or(0, SnapshotPeers::count) + usize::from(self.viewer.is_some());
        out.reserve(
            15 + self.peers.map_or(0, |peers| peers.data.len())
                + if self.viewer.is_some() { 17 } else { 0 },
        );
        write_binary(out, |writer| {
            writer.write_u64(self.tick);
            writer.write_i32(self.character_id as i32);
            writer.write_u8(u8::from(self.rejected));
            writer.write_u16(peer_count as u16);
            if let Some(peers) = self.peers {
                writer.write_bytes(peers.data.bytes());
            }
            if let Some(viewer) = self.viewer {
                write_peer(writer, viewer);
            }
            Ok(())
        })
    }
}

/// The five-tick movement state. The payload matches `EnterWorldSnapshot`; the
/// message type tells join and re-enter frames apart from later updates.
#[derive(Debug, Clone, Copy)]
pub struct EntityPositionCorrection<'a> {
    pub snapshot: EnterWorldSnapshot<'a>,
}

impl NetEncodable for EntityPositionCorrection<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::EntityPositionCorrection
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        self.snapshot.write_payload(out)
    }
}

fn write_peer(writer: &mut Writer, peer: &Snapshot) {
    writer.write_i32(peer.id as i32);
    writer.write_i32(peer.position.x);
    writer.write_i32(peer.position.height);
    writer.write_i32(peer.position.y);
    writer.write_u8(u8::from(peer.moving));
}
