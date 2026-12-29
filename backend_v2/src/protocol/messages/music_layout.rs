//! `MUSIC_LAYOUT`: the songs of every map in playing order. Clients before
//! build 19 drop the connection when they receive it.

use crate::game::models::music::Music;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

/// The first client that knows this message.
pub const SINCE_BUILD: i32 = 19;

#[derive(Debug)]
pub struct MusicLayout<'a>(pub &'a Music);

impl NetEncodable for MusicLayout<'_> {
    fn message_type(&self) -> MessageType {
        MessageType::MusicLayout
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            let regions = self.0.playing();
            writer.write_u16_list_len(regions.len())?;
            for (region, songs) in regions {
                writer.write_string(region)?;
                writer.write_u16_list_len(songs.len())?;
                for song in songs {
                    writer.write_string(song)?;
                }
            }
            Ok(())
        })
    }
}
