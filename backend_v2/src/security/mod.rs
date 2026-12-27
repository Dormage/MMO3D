//! Account credentials. The stored format matches the Java PasswordHasher so
//! either server can read the same accounts table.

pub mod bot_key;
pub mod password;

pub use password::{constant_time_equals, hash, is_hash, verify};
