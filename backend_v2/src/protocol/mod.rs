//! Frozen wire protocol shared with the Godot client.

pub mod binary;
pub mod codec;
pub mod error;
pub mod message_type;
pub mod packet;

pub use binary::{MAX_STRING_BYTES, Reader, Writer};
pub use codec::{decode, encode};
pub use error::ProtocolError;
pub use message_type::MessageType;
pub use packet::{HEADER_SIZE, MAX_LENGTH, MIN_LENGTH, Packet};
