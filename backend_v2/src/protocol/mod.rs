//! Frozen wire protocol shared with the Godot client.
//!
//! Packets and framing stay inside this module. Game code sends a message
//! struct that implements `NetEncodable`, and receives events decoded from
//! client packets.

mod binary;
mod codec;
mod error;
mod from_packet;
mod message_type;
mod packet;

pub mod messages;
pub mod net;
pub mod requests;

pub use error::ProtocolError;
#[cfg(test)]
pub(crate) use from_packet::from_client_packet;
pub use message_type::MessageType;
pub use messages::{EncodedMessage, EncodedPayload, NetEncodable};

#[cfg(test)]
pub use codec::{decode, encode};
#[cfg(test)]
pub use packet::{HEADER_SIZE, MAX_LENGTH, Packet};
