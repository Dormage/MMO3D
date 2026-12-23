//! Fixed-width readers and writers matching the Java `PacketDecoder` and
//! `PacketEncoder` helpers. All integers are big-endian.

use crate::protocol::error::ProtocolError;

pub const MAX_STRING_BYTES: usize = 1024;

pub struct Reader<'a> {
    data: &'a [u8],
    position: usize,
}

impl<'a> Reader<'a> {
    pub fn new(data: &'a [u8]) -> Self {
        Self { data, position: 0 }
    }

    pub fn remaining(&self) -> usize {
        self.data.len() - self.position
    }

    pub fn is_empty(&self) -> bool {
        self.remaining() == 0
    }

    fn take(&mut self, count: usize) -> Result<&'a [u8], ProtocolError> {
        let remaining = self.remaining();
        if remaining < count {
            return Err(ProtocolError::NotEnoughBytes {
                needed: count,
                remaining,
            });
        }
        let slice = &self.data[self.position..self.position + count];
        self.position += count;
        Ok(slice)
    }

    pub fn read_bytes(&mut self, count: usize) -> Result<&'a [u8], ProtocolError> {
        self.take(count)
    }

    pub fn read_u8(&mut self) -> Result<u8, ProtocolError> {
        Ok(self.take(1)?[0])
    }

    pub fn read_u16(&mut self) -> Result<u16, ProtocolError> {
        let bytes = self.take(2)?;
        Ok(u16::from_be_bytes([bytes[0], bytes[1]]))
    }

    /// Java's `readUint64` rejects values with the top bit set because it
    /// returns a signed `long`.
    #[cfg(test)]
    pub fn read_u64(&mut self) -> Result<u64, ProtocolError> {
        let bytes = self.take(8)?;
        let value = u64::from_be_bytes([
            bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], bytes[6], bytes[7],
        ]);
        if value > i64::MAX as u64 {
            return Err(ProtocolError::Uint64OutOfRange);
        }
        Ok(value)
    }

    pub fn read_i32(&mut self) -> Result<i32, ProtocolError> {
        let bytes = self.take(4)?;
        Ok(i32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]))
    }

    pub fn read_i64(&mut self) -> Result<i64, ProtocolError> {
        let bytes = self.take(8)?;
        Ok(i64::from_be_bytes([
            bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], bytes[6], bytes[7],
        ]))
    }

    #[cfg_attr(not(test), allow(dead_code))]
    pub fn read_f64(&mut self) -> Result<f64, ProtocolError> {
        let bytes = self.take(8)?;
        Ok(f64::from_be_bytes([
            bytes[0], bytes[1], bytes[2], bytes[3], bytes[4], bytes[5], bytes[6], bytes[7],
        ]))
    }

    pub fn read_string(&mut self) -> Result<String, ProtocolError> {
        self.read_string_with_limit(MAX_STRING_BYTES)
    }

    pub fn read_string_with_limit(&mut self, limit: usize) -> Result<String, ProtocolError> {
        let length = usize::from(self.read_u16()?);
        if length > limit {
            return Err(ProtocolError::StringTooLong { bytes: length });
        }
        let bytes = self.take(length)?;
        Ok(String::from_utf8_lossy(bytes).into_owned())
    }
}

#[derive(Debug, Default, Clone)]
pub struct Writer {
    bytes: Vec<u8>,
}

impl Writer {
    #[cfg(test)]
    pub fn new() -> Self {
        Self { bytes: Vec::new() }
    }

    pub fn with_buffer(bytes: Vec<u8>) -> Self {
        Self { bytes }
    }

    pub fn len(&self) -> usize {
        self.bytes.len()
    }

    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn write_bytes(&mut self, bytes: &[u8]) {
        self.bytes.extend_from_slice(bytes);
    }

    pub fn write_u8(&mut self, value: u8) {
        self.bytes.push(value);
    }

    pub fn write_u16(&mut self, value: u16) {
        self.bytes.extend_from_slice(&value.to_be_bytes());
    }

    pub fn write_u16_list_len(&mut self, value: usize) -> Result<(), ProtocolError> {
        let count = u16::try_from(value).map_err(|_| ProtocolError::Serialization {
            message: format!("list length {value} exceeds {0}", u16::MAX),
        })?;
        self.write_u16(count);
        Ok(())
    }

    pub fn write_u64(&mut self, value: u64) {
        self.bytes.extend_from_slice(&value.to_be_bytes());
    }

    pub fn write_i32(&mut self, value: i32) {
        self.bytes.extend_from_slice(&value.to_be_bytes());
    }

    pub fn write_i64(&mut self, value: i64) {
        self.bytes.extend_from_slice(&value.to_be_bytes());
    }

    pub fn write_f64(&mut self, value: f64) {
        self.bytes.extend_from_slice(&value.to_be_bytes());
    }

    pub fn write_string(&mut self, value: &str) -> Result<(), ProtocolError> {
        let bytes = value.as_bytes();
        if bytes.len() > MAX_STRING_BYTES {
            return Err(ProtocolError::StringTooLong { bytes: bytes.len() });
        }
        self.write_u16(bytes.len() as u16);
        self.write_bytes(bytes);
        Ok(())
    }

    pub fn into_bytes(self) -> Vec<u8> {
        self.bytes
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reader_checks_bounds() {
        let mut reader = Reader::new(&[0x01]);
        assert_eq!(reader.read_u8().unwrap(), 1);
        assert_eq!(
            reader.read_u16(),
            Err(ProtocolError::NotEnoughBytes {
                needed: 2,
                remaining: 0
            })
        );
    }

    #[test]
    fn strings_round_trip_and_limit_bytes() {
        let mut writer = Writer::new();
        writer.write_string("héllo").unwrap();
        let bytes = writer.into_bytes();
        assert_eq!(bytes[..2], [0x00, 0x06]);
        let mut reader = Reader::new(&bytes);
        assert_eq!(reader.read_string().unwrap(), "héllo");
        assert!(reader.is_empty());

        let mut writer = Writer::new();
        assert_eq!(
            writer.write_string(&"x".repeat(1025)),
            Err(ProtocolError::StringTooLong { bytes: 1025 })
        );
    }

    #[test]
    fn u64_rejects_high_bit_values() {
        let mut reader = Reader::new(&[0xFF; 8]);
        assert_eq!(reader.read_u64(), Err(ProtocolError::Uint64OutOfRange));
    }
}
