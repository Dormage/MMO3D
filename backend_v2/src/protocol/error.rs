//! Wire-format errors. Mirrors the failure cases of the Java codec.

use std::fmt;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ProtocolError {
    TooShort { actual: usize },
    TooLong { actual: usize },
    DeclaredLengthTooSmall { declared: u16 },
    DeclaredLengthTooLong { declared: u16 },
    LengthMismatch { declared: u16, actual: usize },
    UnknownMessageType { value: u16 },
    BadChecksum { expected: u16, actual: u16 },
    NotEnoughBytes { needed: usize, remaining: usize },
    StringTooLong { bytes: usize },
    Uint64OutOfRange,
    Serialization { message: String },
}

impl fmt::Display for ProtocolError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooShort { actual } => {
                write!(formatter, "packet length is smaller than header: {actual}")
            }
            Self::TooLong { actual } => {
                write!(formatter, "packet length exceeds maximum: {actual}")
            }
            Self::DeclaredLengthTooSmall { declared } => {
                write!(formatter, "declared packet length is too small: {declared}")
            }
            Self::DeclaredLengthTooLong { declared } => {
                write!(
                    formatter,
                    "declared packet length exceeds maximum: {declared}"
                )
            }
            Self::LengthMismatch { declared, actual } => write!(
                formatter,
                "declared packet length {declared} does not match actual size {actual}"
            ),
            Self::UnknownMessageType { value } => {
                write!(formatter, "unknown message type: {value}")
            }
            Self::BadChecksum { expected, actual } => {
                write!(
                    formatter,
                    "invalid packet checksum: expected {expected}, got {actual}"
                )
            }
            Self::NotEnoughBytes { needed, remaining } => write!(
                formatter,
                "not enough bytes remaining: need {needed}, have {remaining}"
            ),
            Self::StringTooLong { bytes } => {
                write!(formatter, "string exceeds maximum byte length: {bytes}")
            }
            Self::Uint64OutOfRange => write!(formatter, "uint64 value out of range"),
            Self::Serialization { message } => {
                write!(formatter, "message serialization failed: {message}")
            }
        }
    }
}

impl std::error::Error for ProtocolError {}
